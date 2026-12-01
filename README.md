# Indy-2: Multi-Translation Analysis

**Multi-hop translation benchmarking powered by Google Translate and semantic similarity analysis.**

Indy-2 is a web-based prototype that explores how the meaning of an English sentence may change as it is translated through a sequence of languages and then returned to English. Users configure a translation chain, run an analysis, review the intermediate translations, and examine similarity and estimated meaning-loss metrics.

## Project

- **Project:** Indy-2 — Multi-Translation Analysis
- **Course:** AI 7993 – W01
- **Semester:** Fall 2026
- **Team:** Nathan Lathrop and Coy Korak

## Live Demo

- **Website:** https://nathan-lathrop.github.io/multi-translation.github.io/

> The project is a capstone prototype. Similarity and meaning-loss metrics are estimates produced by a pretrained model, not a definitive human evaluation of linguistic meaning.

## Features

- Enter an English sentence to analyze.
- Configure a translation chain with **1 to 10 language steps**.
- Choose a language for each step or use the Random option.
- Search supported languages in the language selectors.
- Translate sequentially using Google Cloud Translation.
- Review intermediate translation results and English comparison text.
- Examine semantic-similarity, estimated meaning-loss, and step-level change metrics.
- Identify where the largest measured change occurs in the translation chain.
- Create an account and sign in.
- Save and revisit translation history when signed in.

## How It Works

1. **English input:** The user enters a sentence.
2. **Chain configuration:** The user selects a language path of up to ten translation steps.
3. **Multi-hop translation:** The backend translates the text sequentially through the selected languages.
4. **English comparison:** The system produces English text for comparison during the translation workflow.
5. **Similarity evaluation:** A pretrained semantic-similarity model evaluates the English text versions.
6. **Metrics:** The backend returns similarity, estimated meaning-loss, and step-level comparison information.
7. **Results:** The frontend presents the translation steps and analysis.
8. **History:** When authenticated, the user's completed translation can be saved to their personal history.

## System Architecture

The prototype consists of the following components:

| Component | Technology | Responsibility |
|---|---|---|
| Frontend | HTML, CSS, JavaScript; GitHub Pages | User input, language-chain controls, results, navigation, and history interface |
| API backend | Python, FastAPI; Google Cloud Run | API endpoints, translation workflow, result processing, and semantic scoring |
| Translation service | Google Cloud Translation | Translates text through each selected language step |
| Similarity model | `cross-encoder/stsb-roberta-base` via Sentence Transformers | Scores semantic similarity between English text versions |
| Authentication | Firebase Authentication | Account registration and sign-in |
| History database | Cloud Firestore | Stores translation history for authenticated users |

### Architecture overview

```mermaid
flowchart LR
    A[Browser Frontend<br/>GitHub Pages] -->|HTTPS API requests| B[FastAPI Backend<br/>Cloud Run]
    B --> C[Google Cloud Translation API]
    B --> D[Semantic Similarity Model<br/>cross-encoder/stsb-roberta-base]
    A --> E[Firebase Authentication]
    A --> F[Cloud Firestore<br/>User Translation History]
```

## Semantic Metrics

The application uses the pretrained **`cross-encoder/stsb-roberta-base`** model through the Sentence Transformers framework to evaluate English text comparisons.

The results include:

- **Similarity score:** A model-derived similarity value displayed on a 0–100 scale. Higher scores indicate greater estimated semantic similarity.
- **Estimated meaning loss:** Calculated as `100 - similarity score`.
- **Step-level change:** Comparison information used to observe changes between translation stages.
- **Largest measured change:** Highlights the step associated with the largest observed change in the analysis.

These metrics should be interpreted as estimates. A model score may not capture every nuance, idiom, cultural reference, sarcasm, or contextual meaning.

## Translation Chain

The language path can contain up to ten steps. At each step, the text is translated into the selected target language. The backend coordinates the translation sequence and returns the resulting translation data and analysis to the frontend.

The language list is retrieved from the backend, allowing the frontend to populate its language-selection controls with supported languages.

## User Accounts and Translation History

Firebase is used for authentication and translation history:

- Firebase Authentication provides account registration and sign-in.
- Firestore stores completed translation records for authenticated users.
- History records include the original text, language path, timestamp, and translation results.
- Translation history is associated with the authenticated user's account.

Unauthenticated users can run translations, but their translations are not saved to account history.

## Technology Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend API:** Python, FastAPI
- **Translation:** Google Cloud Translation API
- **Semantic scoring:** Sentence Transformers and `cross-encoder/stsb-roberta-base`
- **Backend hosting:** Google Cloud Run
- **Frontend hosting:** GitHub Pages
- **Authentication:** Firebase Authentication
- **Database:** Cloud Firestore
- **Version control:** Git and GitHub

## Deployment

### Frontend

The static frontend is deployed using GitHub Pages.

Live site: https://nathan-lathrop.github.io/multi-translation.github.io/

### Backend

The FastAPI backend is deployed to Google Cloud Run. The frontend communicates with the backend over HTTPS.

The backend requires configuration for the Google Cloud project and Translation API access. Deployment settings, service-account permissions, and environment variables must be configured for the deployment environment.

### Firebase

Firebase Authentication and Firestore are configured in the Firebase project used by the frontend. Authentication and Firestore security rules should be configured to restrict translation-history access to the appropriate authenticated user.

## Running / Developing the Project

The hosted website can be used for the demonstration without setting up a local development environment.

For local development or reproducing the deployment, developers will need access to the source repositories and the required Google Cloud and Firebase configuration.

1. Clone the project repository.
2. Configure the frontend Firebase settings for the Firebase project.
3. Configure the backend's Google Cloud project and Translation API access.
4. Install the backend dependencies listed in its dependency file.
5. Run the FastAPI backend locally and verify the language-list and translation endpoints.
6. Configure the frontend to use the local backend URL for development.
7. Test translation, semantic scoring, authentication, and history features.
8. Deploy the backend to Cloud Run and publish the frontend through GitHub Pages when ready.

> Do not commit API keys, credentials, service-account key files, tokens, or other secrets to GitHub.

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/languages` | `GET` | Returns the supported languages used by the frontend selectors. |
| `/translate` | `POST` | Accepts text and a selected language path; performs the translation workflow and returns translation results and metrics. |

## Testing

The project test plan covers areas including:

- Registration, sign-in, sign-out, and authentication errors.
- Translation-chain selection and chain lengths.
- Language selection and Random language behavior.
- Translation input validation and request failures.
- Translation output and result-page display.
- Similarity and estimated meaning-loss metrics.
- Translation-history saving, retrieval, and reopening.
- User-history isolation.
- Navigation, responsiveness, and browser behavior.

Test execution results should be recorded separately from the test plan. Passing tests and known defects should be documented based on actual execution rather than assumed.

## Project Documentation

Additional project documents can be added to or linked from the repository as they are finalized:

- Project Plan
- Software Requirements Specification (SRS)
- Software Design Description (SDD)
- Final Report
- Test Plan / Test Results
- Prototype and final presentation materials

## Team

| Team Member | Role / Contributions |
|---|---|
| Nathan Lathrop | Team leader, documentation, testing, and website development |
| Coy Korak | Lead developer, AI/software development, and website development |

## Project Website

https://nathan-lathrop.github.io/multi-translation.github.io/

---

*Indy-2 Multi-Translation Analysis — AI 7993, Fall 2026.*
