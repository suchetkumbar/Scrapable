import { Link } from "react-router-dom";

import { buttonClasses } from "@/components/ui/button-classes";

export default function NotFound() {
  return <EmptyPage title="This page doesn't exist" body="The address may be mistyped, or the link may be out of date." />;
}

export function EmptyPage({ title, body }: { title: string; body: string }) {
  return (
    <section className="py-20">
      <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
      <p className="mt-3 max-w-prose text-muted-foreground">{body}</p>
      <div className="mt-6 flex gap-2">
        <Link to="/" className={buttonClasses("primary")}>
          Scrape a page
        </Link>
        <Link to="/history" className={buttonClasses("secondary")}>
          Open history
        </Link>
      </div>
    </section>
  );
}
