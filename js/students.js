import { db, storage } from './firebase-config.js';
import {
  collection, addDoc, updateDoc, deleteDoc,
  doc, onSnapshot, query, orderBy, serverTimestamp
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";
import {
  ref, uploadBytes, getDownloadURL, deleteObject
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-storage.js";

const COLLECTION = 'students';

export function listenStudents(callback) {
  const q = query(collection(db, COLLECTION), orderBy('createdAt', 'desc'));
  return onSnapshot(q, snap => {
    const students = snap.docs.map(d => ({ id: d.id, ...d.data() }));
    callback(students);
  });
}

export async function addStudent(data, photoFile) {
  let photoURL = '';
  if (photoFile) {
    const storageRef = ref(storage, `students/${Date.now()}_${photoFile.name}`);
    await uploadBytes(storageRef, photoFile);
    photoURL = await getDownloadURL(storageRef);
  }
  await addDoc(collection(db, COLLECTION), {
    ...data, photoURL, createdAt: serverTimestamp()
  });
}

export async function updateStudent(id, data, photoFile, oldPhotoURL) {
  let photoURL = oldPhotoURL || '';
  if (photoFile) {
    if (oldPhotoURL) {
      try { await deleteObject(ref(storage, oldPhotoURL)); } catch (_) {}
    }
    const storageRef = ref(storage, `students/${Date.now()}_${photoFile.name}`);
    await uploadBytes(storageRef, photoFile);
    photoURL = await getDownloadURL(storageRef);
  }
  await updateDoc(doc(db, COLLECTION, id), { ...data, photoURL });
}

export async function deleteStudent(id, photoURL) {
  if (photoURL) {
    try { await deleteObject(ref(storage, photoURL)); } catch (_) {}
  }
  await deleteDoc(doc(db, COLLECTION, id));
}
