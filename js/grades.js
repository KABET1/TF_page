import { db } from './firebase-config.js';
import {
  collection, addDoc, updateDoc, deleteDoc,
  doc, onSnapshot, query, orderBy, serverTimestamp
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";

const COLLECTION = 'grades';

export function listenGrades(callback) {
  const q = query(collection(db, COLLECTION), orderBy('date', 'desc'));
  return onSnapshot(q, snap => {
    const grades = snap.docs.map(d => ({ id: d.id, ...d.data() }));
    callback(grades);
  });
}

export async function addGrade(data) {
  return await addDoc(collection(db, COLLECTION), {
    ...data,
    createdAt: serverTimestamp()
  });
}

export async function updateGrade(id, data) {
  await updateDoc(doc(db, COLLECTION, id), data);
}

export async function deleteGrade(id) {
  await deleteDoc(doc(db, COLLECTION, id));
}

export function getLetterGrade(score, maxScore) {
  const pct = (score / maxScore) * 100;
  if (pct >= 90) return 'A';
  if (pct >= 80) return 'B';
  if (pct >= 70) return 'C';
  if (pct >= 60) return 'D';
  return 'F';
}

export function getGradeClass(letter) {
  return { A: 'grade-a', B: 'grade-b', C: 'grade-c', D: 'grade-d', F: 'grade-f' }[letter] || 'grade-f';
}
