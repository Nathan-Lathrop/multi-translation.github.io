#Source Code for Indy-2
#Created by Coy Korak
#Made from colab so code is pasted in like cells from colab

#Cell 1
#!pip install -q torch datasets sentencepiece sacrebleu

import os, re, random
from datasets import load_dataset

LANG_CONFIGS = {
    "es": ("Spanish", "en-es"),
    "fr": ("French", "en-fr"),
    "de": ("German", "de-en"),
    "it": ("Italian", "en-it"),
    "pt": ("Portuguese", "en-pt"),
}

os.makedirs("data", exist_ok=True)
SAMPLES_PER_LANG = 120000  # 600,000 clean pairs total
VAL_PER_LANG = 1000

url_re = re.compile(r"https?://|www\.|@|<[^>]+>")

def is_clean_pair(en: str, tgt: str) -> bool:
    if not en or not tgt:
        return False
    if en.lower() == tgt.lower():  # Drop untranslated duplicates
        return False
    if url_re.search(en) or url_re.search(tgt):
        return False
    en_words, tgt_words = en.split(), tgt.split()
    if not (3 <= len(en_words) <= 35 and 3 <= len(tgt_words) <= 35):
        return False
    ratio = len(tgt_words) / len(en_words)
    if ratio < 0.5 or ratio > 2.0:  # Drop misaligned sentence pairs
        return False
    # Require mostly alphabetic characters
    en_alpha = sum(c.isalpha() for c in en) / max(len(en), 1)
    tgt_alpha = sum(c.isalpha() for c in tgt) / max(len(tgt), 1)
    return en_alpha > 0.65 and tgt_alpha > 0.65

train_split = []
val_split_by_lang = {}

for lang_code, (lang_name, config_name) in LANG_CONFIGS.items():
    print(f"Downloading & filtering {lang_name} ({config_name})...")
    ds = load_dataset("Helsinki-NLP/opus-100", config_name, split="train").shuffle(seed=42)
    clean_pairs = []
    target_total = SAMPLES_PER_LANG + VAL_PER_LANG

    for row in ds["translation"]:
        en_text = " ".join(row["en"].strip().split())
        tgt_text = " ".join(row[lang_code].strip().split())
        if is_clean_pair(en_text, tgt_text):
            clean_pairs.append((f"<2{lang_code}> {en_text}", tgt_text))
            if len(clean_pairs) >= target_total:
                break

    val_split_by_lang[lang_code] = clean_pairs[:VAL_PER_LANG]
    train_split.extend(clean_pairs[VAL_PER_LANG:])
    print(f"  -> Kept {len(clean_pairs) - VAL_PER_LANG:,} train | {VAL_PER_LANG:,} val")

random.seed(42)
random.shuffle(train_split)
val_split_all = [pair for pairs in val_split_by_lang.values() for pair in pairs]
print(f"\nTotal Clean Train: {len(train_split):,} | Total Val: {len(val_split_all):,}")
print("Sample filtered pairs:", train_split[:3])

# Write ONLY training text for SentencePiece tokenizer
with open("data/corpus.txt", "w", encoding="utf-8") as f:
    for src, tgt in train_split:
        f.write(src + "\n" + tgt + "\n")


#Cell 2
import sentencepiece as spm

LANG_TAGS = [f"<2{code}>" for code in LANG_CONFIGS.keys()]

spm.SentencePieceTrainer.train(
    input="data/corpus.txt",
    model_prefix="custom_mt_spm",
    vocab_size=16000,
    model_type="bpe",
    character_coverage=0.9995,
    input_sentence_size=400000,
    shuffle_input_sentence=True,
    pad_id=0,
    unk_id=1,
    bos_id=2,
    eos_id=3,
    user_defined_symbols=LANG_TAGS
)

sp = spm.SentencePieceProcessor(model_file="custom_mt_spm.model")
print("Vocab size:", sp.get_piece_size())
print("Sample encoding:", sp.encode("<2de> Where is the nearest train station?", out_type=str))

#Cell 3
import math
import torch
import torch.nn as nn

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

class PositionalEncoding(nn.Module):
    def __init__(self, d_model: int, dropout: float = 0.1, max_len: int = 512):
        super().__init__()
        self.dropout = nn.Dropout(p=dropout)
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        self.register_buffer("pe", pe.unsqueeze(0))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.dropout(x + self.pe[:, :x.size(1)])

class CustomSeq2SeqTransformer(nn.Module):
    def __init__(self, vocab_size: int, d_model: int = 384, nhead: int = 8,
                 num_encoder_layers: int = 4, num_decoder_layers: int = 4,
                 dim_feedforward: int = 1536, dropout: float = 0.1, pad_id: int = 0):
        super().__init__()
        self.d_model = d_model
        self.pad_id = pad_id
        self.embedding = nn.Embedding(vocab_size, d_model, padding_idx=pad_id)
        self.pos_encoder = PositionalEncoding(d_model, dropout)
        self.transformer = nn.Transformer(
            d_model=d_model,
            nhead=nhead,
            num_encoder_layers=num_encoder_layers,
            num_decoder_layers=num_decoder_layers,
            dim_feedforward=dim_feedforward,
            dropout=dropout,
            batch_first=True,
            norm_first=True  # Pre-LN: dramatically more stable from scratch
        )
        self.fc_out = nn.Linear(d_model, vocab_size, bias=False)

        # Initialize Transformer weights, then proper embedding init + weight tying
        for p in self.transformer.parameters():
            if p.dim() > 1:
                nn.init.xavier_uniform_(p)
        nn.init.normal_(self.embedding.weight, mean=0.0, std=d_model ** -0.5)
        self.embedding.weight.data[pad_id].zero_()
        self.fc_out.weight = self.embedding.weight  # Weight tying

    def encode(self, src: torch.Tensor):
        src_pad_mask = (src == self.pad_id)
        src_emb = self.pos_encoder(self.embedding(src) * math.sqrt(self.d_model))
        memory = self.transformer.encoder(src_emb, src_key_padding_mask=src_pad_mask)
        return memory, src_pad_mask

    def decode_step(self, tgt: torch.Tensor, memory: torch.Tensor, src_pad_mask: torch.Tensor):
        tgt_len = tgt.size(1)
        tgt_pad_mask = (tgt == self.pad_id)
        tgt_causal_mask = torch.triu(torch.ones(tgt_len, tgt_len, device=tgt.device, dtype=torch.bool), diagonal=1)
        tgt_emb = self.pos_encoder(self.embedding(tgt) * math.sqrt(self.d_model))
        out = self.transformer.decoder(
            tgt=tgt_emb,
            memory=memory,
            tgt_mask=tgt_causal_mask,
            tgt_key_padding_mask=tgt_pad_mask,
            memory_key_padding_mask=src_pad_mask,
            tgt_is_causal=True
        )
        return self.fc_out(out)

    def forward(self, src: torch.Tensor, tgt: torch.Tensor) -> torch.Tensor:
        memory, src_pad_mask = self.encode(src)
        return self.decode_step(tgt, memory, src_pad_mask)


#Cell 4 Training Section
import time
import sacrebleu
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader

# Pre-tokenize once for fast GPU throughput
print("Pre-tokenizing dataset...")
MAX_LEN = 64
train_encoded = [
    ([2] + sp.encode(s)[:MAX_LEN - 2] + [3], [2] + sp.encode(t)[:MAX_LEN - 2] + [3])
    for s, t in train_split
]
val_encoded = [
    ([2] + sp.encode(s)[:MAX_LEN - 2] + [3], [2] + sp.encode(t)[:MAX_LEN - 2] + [3])
    for s, t in val_split_all
]

class PreTokenizedDataset(Dataset):
    def __init__(self, data):
        self.data = data
    def __len__(self):
        return len(self.data)
    def __getitem__(self, idx):
        s, t = self.data[idx]
        return torch.tensor(s, dtype=torch.long), torch.tensor(t, dtype=torch.long)

def collate_fn(batch):
    src_batch, tgt_batch = zip(*batch)
    return (
        nn.utils.rnn.pad_sequence(src_batch, batch_first=True, padding_value=0),
        nn.utils.rnn.pad_sequence(tgt_batch, batch_first=True, padding_value=0)
    )

BATCH_SIZE = 128
train_loader = DataLoader(
    PreTokenizedDataset(train_encoded), batch_size=BATCH_SIZE, shuffle=True,
    collate_fn=collate_fn, num_workers=2, pin_memory=True
)
val_loader = DataLoader(
    PreTokenizedDataset(val_encoded), batch_size=BATCH_SIZE, shuffle=False,
    collate_fn=collate_fn, num_workers=2, pin_memory=True
)

model = CustomSeq2SeqTransformer(
    vocab_size=sp.get_piece_size(),
    d_model=384, nhead=8,
    num_encoder_layers=4, num_decoder_layers=4,
    dim_feedforward=1536, dropout=0.1
).to(device)

EPOCHS = 15
TOTAL_STEPS = EPOCHS * len(train_loader)
WARMUP_STEPS = int(0.06 * TOTAL_STEPS)

optimizer = torch.optim.AdamW(model.parameters(), lr=7e-4, betas=(0.9, 0.98), eps=1e-9, weight_decay=0.01)

def lr_lambda(step):
    if step < WARMUP_STEPS:
        return float(step + 1) / float(max(1, WARMUP_STEPS))
    progress = float(step - WARMUP_STEPS) / float(max(1, TOTAL_STEPS - WARMUP_STEPS))
    return max(0.05, 0.5 * (1.0 + math.cos(math.pi * progress)))

scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)
criterion = nn.CrossEntropyLoss(ignore_index=0, label_smoothing=0.1)
scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

print(f"Parameters: {sum(p.numel() for p in model.parameters()):,} | Total steps: {TOTAL_STEPS:,}")

best_val_loss = float("inf")

for epoch in range(1, EPOCHS + 1):
    t0 = time.time()
    model.train()
    train_loss = 0.0

    for src, tgt in train_loader:
        src, tgt = src.to(device, non_blocking=True), tgt.to(device, non_blocking=True)
        optimizer.zero_grad(set_to_none=True)

        with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
            logits = model(src, tgt[:, :-1])
            loss = criterion(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))

        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(optimizer)
        scaler.update()
        scheduler.step()
        train_loss += loss.item()

    model.eval()
    val_loss = 0.0
    with torch.no_grad():
        for src, tgt in val_loader:
            src, tgt = src.to(device, non_blocking=True), tgt.to(device, non_blocking=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                logits = model(src, tgt[:, :-1])
                loss = criterion(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))
            val_loss += loss.item()

    avg_train = train_loss / len(train_loader)
    avg_val = val_loss / len(val_loader)
    lr_now = scheduler.get_last_lr()[0]
    print(f"Epoch {epoch:02d}/{EPOCHS} | Train: {avg_train:.4f} | Val: {avg_val:.4f} | LR: {lr_now:.2e} | {time.time() - t0:.1f}s")

    if avg_val < best_val_loss:
        best_val_loss = avg_val
        torch.save({
            "model_state_dict": model.state_dict(),
            "vocab_size": sp.get_piece_size(),
            "d_model": 384,
            "nhead": 8,
            "num_encoder_layers": 4,
            "num_decoder_layers": 4,
            "dim_feedforward": 1536,
            "norm_first": True,
            "tie_weights": True
        }, "custom_translator.pt")

# --- Load Best Checkpoint & Run Per-Language sacreBLEU (Greedy + Beam Search) ---
ckpt = torch.load("custom_translator.pt", map_location=device, weights_only=True)
model.load_state_dict(ckpt["model_state_dict"])
model.eval()

@torch.no_grad()
def greedy_decode_batch(src_texts, max_len=64):
    src_tensors = [torch.tensor([2] + sp.encode(t)[:max_len - 2] + [3]) for t in src_texts]
    src_padded = nn.utils.rnn.pad_sequence(src_tensors, batch_first=True, padding_value=0).to(device)
    memory, src_pad_mask = model.encode(src_padded)

    batch_size = src_padded.size(0)
    tgt_ids = torch.full((batch_size, 1), 2, dtype=torch.long, device=device)
    finished = torch.zeros(batch_size, dtype=torch.bool, device=device)

    for _ in range(max_len):
        logits = model.decode_step(tgt_ids, memory, src_pad_mask)
        next_tokens = logits[:, -1, :].argmax(dim=-1)
        tgt_ids = torch.cat([tgt_ids, next_tokens.unsqueeze(1)], dim=1)
        finished |= (next_tokens == 3)
        if finished.all():
            break

    outputs = []
    for row in tgt_ids.tolist():
        tokens = row[1:]
        if 3 in tokens:
            tokens = tokens[:tokens.index(3)]
        outputs.append(sp.decode(tokens))
    return outputs

@torch.no_grad()
def beam_decode_single(src_text, beam_width=4, alpha=0.7, max_len=64):
    src_ids = [2] + sp.encode(src_text)[:max_len - 2] + [3]
    src_tensor = torch.tensor([src_ids], dtype=torch.long, device=device)
    memory, src_pad_mask = model.encode(src_tensor)

    beams = [(0.0, [2])]
    completed = []
    for _ in range(max_len):
        candidates = []
        for lp, seq in beams:
            if seq[-1] == 3:
                completed.append((lp, seq))
                continue
            tgt_tensor = torch.tensor([seq], dtype=torch.long, device=device)
            logits = model.decode_step(tgt_tensor, memory, src_pad_mask)
            log_probs = F.log_softmax(logits[0, -1, :], dim=-1)
            topk_p, topk_i = torch.topk(log_probs, beam_width)
            for p, tid in zip(topk_p.tolist(), topk_i.tolist()):
                candidates.append((lp + p, seq + [tid]))
        if not candidates:
            break
        candidates.sort(key=lambda x: x[0] / (((5.0 + len(x[1])) / 6.0) ** alpha), reverse=True)
        beams = candidates[:beam_width]
        if all(s[-1] == 3 for _, s in beams):
            completed.extend(beams)
            break

    if not completed:
        completed = beams
    best_seq = max(completed, key=lambda x: x[0] / (((5.0 + len(x[1])) / 6.0) ** alpha))[1]
    return sp.decode([t for t in best_seq if t not in (0, 2, 3)])

print("\n--- Per-Language Validation sacreBLEU (n=250 Greedy | n=100 Beam k=4) ---")
for code, (lang_name, _) in LANG_CONFIGS.items():
    eval_subset = val_split_by_lang[code][:250]
    srcs = [s for s, _ in eval_subset]
    refs = [t for _, t in eval_subset]

    greedy_hyps = []
    for i in range(0, len(srcs), 64):
        greedy_hyps.extend(greedy_decode_batch(srcs[i:i + 64]))
    greedy_bleu = sacrebleu.corpus_bleu(greedy_hyps, [refs]).score

    beam_hyps = [beam_decode_single(s, beam_width=4, alpha=0.7) for s in srcs[:100]]
    beam_bleu = sacrebleu.corpus_bleu(beam_hyps, [refs[:100]]).score

    print(f"{lang_name:10s} ({code}) | Greedy BLEU: {greedy_bleu:5.2f} | Beam-4 BLEU: {beam_bleu:5.2f}")
    print(f"   SRC : {srcs[0]}")
    print(f"   REF : {refs[0]}")
    print(f"   PRED: {beam_hyps[0]}\n")

from google.colab import files
files.download("custom_translator.pt")
files.download("custom_mt_spm.model")