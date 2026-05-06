import { auth } from './firebase-config.js';
import {
  signInWithEmailAndPassword,
  signOut,
  onAuthStateChanged
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js";

// ===== AUTH STATE =====
export let currentUser = null;

export function initAuth(onLogin, onLogout) {
  onAuthStateChanged(auth, (user) => {
    currentUser = user;
    if (user) {
      onLogin && onLogin(user);
    } else {
      onLogout && onLogout();
    }
  });
}

export async function login(email, password) {
  const cred = await signInWithEmailAndPassword(auth, email, password);
  return cred.user;
}

export async function logout() {
  await signOut(auth);
}

// ===== UI HELPERS =====
export function applyAuthUI(isLoggedIn) {
  const logoutBtn = document.getElementById('logoutBtn');
  const adminActions = document.querySelectorAll('.admin-actions');
  const body = document.body;

  if (logoutBtn) {
    logoutBtn.classList.toggle('visible', isLoggedIn);
  }

  adminActions.forEach(el => el.classList.toggle('visible', isLoggedIn));

  if (isLoggedIn) {
    body.classList.add('logged-in');
  } else {
    body.classList.remove('logged-in');
  }
}
