import styles from "./page.module.css";

// TODO (Phase 8): wire this screen up to the Django REST API.
// See docs/api-design.md for the endpoints this screen consumes.
export default function DashboardPage() {
  return (
    <main className={styles.container}>
      <h1 className={styles.heading}>Dashboard</h1>
      <p className={styles.description}>Summary of your upcoming plan, wardrobe stats, and quick actions.</p>
    </main>
  );
}
