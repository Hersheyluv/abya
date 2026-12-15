import styles from "./page.module.css";

// TODO (Phase 8): wire this screen up to the Django REST API.
// See docs/api-design.md for the endpoints this screen consumes.
export default function BoardPage() {
  return (
    <main className={styles.container}>
      <h1 className={styles.heading}>Outfit Board</h1>
      <p className={styles.description}>View your generated plan, per-garment compatibility breakdowns, and lock/regenerate days.</p>
    </main>
  );
}
