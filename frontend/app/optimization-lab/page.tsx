import styles from "./page.module.css";

// TODO (Phase 8): wire this screen up to the Django REST API.
// See docs/api-design.md for the endpoints this screen consumes.
export default function OptimizationLabPage() {
  return (
    <main className={styles.container}>
      <h1 className={styles.heading}>Optimization Lab</h1>
      <p className={styles.description}>Compare the backtracking baseline against CP-SAT: time, states explored, and scores.</p>
    </main>
  );
}
