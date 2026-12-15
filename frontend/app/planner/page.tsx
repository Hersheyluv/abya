import styles from "./page.module.css";

// TODO (Phase 8): wire this screen up to the Django REST API.
// See docs/api-design.md for the endpoints this screen consumes.
export default function PlannerPage() {
  return (
    <main className={styles.container}>
      <h1 className={styles.heading}>Outfit Planner</h1>
      <p className={styles.description}>Define a multi-day plan: dates, occasions, weather, and locks, then generate it.</p>
    </main>
  );
}
