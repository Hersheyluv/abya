import styles from "./page.module.css";

// TODO (Phase 8): wire this screen up to the Django REST API.
// See docs/api-design.md for the endpoints this screen consumes.
export default function InsightsPage() {
  return (
    <main className={styles.container}>
      <h1 className={styles.heading}>Wardrobe Insights</h1>
      <p className={styles.description}>Analytics on wardrobe utilization, colour/style distribution, and gaps.</p>
    </main>
  );
}
