import Link from "next/link";
import { notFound } from "next/navigation";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

type Page = {
  id: string;
  page_slug: string;
  page_title: string;
  page_content: string | null;
};

async function fetchPage(slug: string): Promise<Page | null> {
  try {
    const res = await fetch(`${API_URL}/api/v1/home/page/${encodeURIComponent(slug)}`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as Page;
  } catch {
    return null;
  }
}

export default async function PolicyPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const page = await fetchPage(slug);
  if (!page) notFound();
  return (
    <main className="surface min-h-screen">
      <header className="container mx-auto px-6 py-6">
        <Link href="/" className="text-xl font-semibold text-brand-600">IonoraConnect</Link>
      </header>
      <article className="container mx-auto max-w-3xl px-6 py-8">
        <h1 className="mb-4 text-3xl font-semibold tracking-tight">{page.page_title}</h1>
        <div className="prose prose-zinc dark:prose-invert" dangerouslySetInnerHTML={{ __html: page.page_content ?? "" }} />
      </article>
    </main>
  );
}
