import { auth } from "./firebase.js";

import {
    onAuthStateChanged,
    signOut
} from "https://www.gstatic.com/firebasejs/10.12.5/firebase-auth.js";

const accountNavLink = document.getElementById("accountNavLink");

if (accountNavLink) {
    onAuthStateChanged(auth, (user) => {
        if (user) {
            accountNavLink.textContent = "Sign Out";
            accountNavLink.href = "#signout";
            accountNavLink.dataset.authenticated = "true";
        } else {
            accountNavLink.textContent = "Sign In";
            accountNavLink.href = "login.html";
            accountNavLink.dataset.authenticated = "false";
        }
    });

    accountNavLink.addEventListener("click", async (event) => {
        if (accountNavLink.dataset.authenticated === "true") {
            event.preventDefault();

            try {
                await signOut(auth);
                accountNavLink.textContent = "Sign In";
                accountNavLink.href = "login.html";
                accountNavLink.dataset.authenticated = "false";
            } catch (error) {
                console.error("Sign-out error:", error);
                alert("Unable to sign out. Please try again.");
            }
        }
    });
}
