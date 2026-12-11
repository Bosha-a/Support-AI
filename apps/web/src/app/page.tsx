import Link from "next/link";

export default function HomePage() {
  return (
    <main>
      <h1>Marketly El Posts</h1>
      <p>Local development stack is running.</p>
      <p>
        <Link href="/sign-in">Sign in</Link>
      </p>
    </main>
  );
}
