import { openDB } from 'idb';

const DB_NAME = 'l3-offline-queue';
const STORE = 'pending';

async function getDB() {
  return openDB(DB_NAME, 1, {
    upgrade(db) {
      if (!db.objectStoreNames.contains(STORE)) {
        db.createObjectStore(STORE, { keyPath: 'id', autoIncrement: true });
      }
    }
  });
}

export async function enqueue(item) {
  const db = await getDB();
  await db.add(STORE, { ...item, queuedAt: new Date().toISOString() });
}

export async function dequeueAll() {
  const db = await getDB();
  return db.getAll(STORE);
}

export async function removeItem(id) {
  const db = await getDB();
  await db.delete(STORE, id);
}

export async function getQueueLength() {
  const db = await getDB();
  return db.count(STORE);
}
