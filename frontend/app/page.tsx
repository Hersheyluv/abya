import styles from "./page.module.css";

export default function HomePage() {
  return (
    <main className={styles.main}>
      <h1 className={styles.title}>ABYA</h1>
      <p className={styles.subtitle}>
        All &apos;Bout Your Aesthetics — constraint-optimized, multi-day outfit
        planning from your own wardrobe. See /dashboard to get started.
      </p>
    </main>
  );
}
