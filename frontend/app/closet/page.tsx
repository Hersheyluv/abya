import styles from "./page.module.css";

// TODO (Phase 8): wire this screen up to the Django REST API.
// See docs/api-design.md for the endpoints this screen consumes.
export default function ClosetPage() {
  return (
    <main className={styles.container}>
      <h1 className={styles.heading}>My Closet</h1>
      <p className={styles.description}>Add, edit, and tag every garment in your digitized wardrobe.</p>
    </main>
  );
}
