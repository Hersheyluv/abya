import styles from "./page.module.css";

// TODO (Phase 8): wire this screen up to the Django REST API.
// See docs/api-design.md for the endpoints this screen consumes.
export default function AestheticPage() {
  return (
    <main className={styles.container}>
      <h1 className={styles.heading}>My Aesthetic</h1>
      <p className={styles.description}>Tune your style profile: preferred colours, styles, and formality range.</p>
    </main>
  );
}
