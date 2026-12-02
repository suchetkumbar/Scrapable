import { Link } from "react-router-dom";

import { buttonClasses } from "@/components/ui/button-classes";

const BOOKS = [
  { title: "A Light in the Attic", price: "£51.77", stock: "In stock" },
  { title: "Tipping the Velvet", price: "£53.74", stock: "In stock" },
  { title: "Soumission", price: "£50.10", stock: "In stock" },
];

/** What signed-out visitors see at "/". */
export default function LandingPage() {
  return (
    <div className="pb-8">
      <section className="grid items-center gap-12 pt-16 sm:pt-24 lg:grid-cols-[1.05fr_1fr]">
        <div>
          <h1 className="text-4xl font-extrabold leading-[1.02] tracking-tight sm:text-[3.6rem]">
            Turn any web page into a table you can watch.
          </h1>
          <p className="mt-5 max-w-prose text-lg text-muted-foreground">
            Scrapable opens pages in a real browser, finds the repeated items on them, and tells you when they
            change. Prices, listings, job boards, changelogs: paste the address and get rows.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/signup" className={buttonClasses("primary", "lg")}>
              Create a free account
            </Link>
            <Link to="/login" className={buttonClasses("secondary", "lg")}>
              Sign in
            </Link>
          </div>
        </div>
        <Specimen />
      </section>

      <section aria-labelledby="find-heading" className="mt-28 grid gap-8 lg:grid-cols-[1fr_1.1fr]">
        <div>
          <h2 id="find-heading" className="text-2xl font-bold tracking-tight">
            Finds the data for you
          </h2>
          <p className="mt-3 max-w-prose text-muted-foreground">
            Repeated items such as product cards, quotes and search results are detected automatically, along
            with their fields. Embedded schema.org data comes out as tables too. When you need exact control,
            save a recipe of CSS selectors and every scrape of that site returns the same columns.
          </p>
        </div>
        <ul className="grid gap-3 text-sm sm:grid-cols-3">
          {[
            ["Follows pagination", "Next links, numbered pages and infinite scroll, up to your limit."],
            ["Explains itself", "Each page is classified, with the signals that decided it."],
            ["Plays fair", "Honours robots.txt and crawl delays, and never touches private networks."],
          ].map(([title, body]) => (
            <li key={title} className="rounded-lg border bg-card p-4">
              <p className="font-semibold">{title}</p>
              <p className="mt-1 text-muted-foreground">{body}</p>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="watch-heading" className="mt-20 grid items-start gap-8 lg:grid-cols-[1fr_1.1fr]">
        <div>
          <h2 id="watch-heading" className="text-2xl font-bold tracking-tight">
            Tells you what changed
          </h2>
          <p className="mt-3 max-w-prose text-muted-foreground">
            Monitors re-check a page on your schedule and compare it with the last check: new rows, removed rows
            and edited values. Alerts go to Slack, Discord, any webhook, or email.
          </p>
        </div>
        <div className="rounded-lg border bg-card p-5" aria-label="Example monitor check">
          <p className="font-semibold">
            <span className="mark">1 added, 1 changed</span>
            <span className="ml-3 text-sm font-normal text-muted-foreground">2 hours ago</span>
          </p>
          <ul className="mt-3 space-y-1.5 text-sm">
            <li>
              <span className="text-muted-foreground">Tipping the Velvet, price: </span>
              <del className="text-muted-foreground">£53.74</del> <span aria-hidden="true">→</span>{" "}
              <ins className="mark no-underline">£49.99</ins>
            </li>
            <li>
              <span className="text-muted-foreground">Added: </span>
              <ins className="mark no-underline">Sharp Objects</ins>
            </li>
          </ul>
        </div>
      </section>

      <section aria-labelledby="use-heading" className="mt-20 grid items-start gap-8 lg:grid-cols-[1fr_1.1fr]">
        <div>
          <h2 id="use-heading" className="text-2xl font-bold tracking-tight">
            Works with your tools
          </h2>
          <p className="mt-3 max-w-prose text-muted-foreground">
            Download any table as CSV or JSON, or a whole page as Markdown. Everything in the app is also a REST
            API with keys, so scripts and pipelines can scrape and watch pages too.
          </p>
        </div>
        <pre className="overflow-x-auto rounded-lg border bg-card p-4 font-mono text-xs leading-relaxed">
          {`curl -X POST https://your-scrapable/api/scrape/jobs \\
  -H "Authorization: Bearer sk_scr_..." \\
  -d '{"url": "https://books.toscrape.com/"}'`}
        </pre>
      </section>

      <section className="mt-24 rounded-lg bg-surface px-6 py-8 sm:px-8">
        <h2 className="text-2xl font-bold tracking-tight">Start with a page you already check by hand.</h2>
        <div className="mt-5">
          <Link to="/signup" className={buttonClasses("primary", "lg")}>
            Create a free account
          </Link>
        </div>
      </section>
    </div>
  );
}

/** A page excerpt with the extracted values marked, beside the table they become. */
function Specimen() {
  return (
    <figure className="relative" aria-label="A product listing and the table Scrapable extracts from it">
      <div className="rounded-lg border bg-card p-5 shadow-sm">
        <p className="font-mono text-xs text-muted-foreground">books.toscrape.com</p>
        <ul className="mt-3 space-y-3">
          {BOOKS.map((book) => (
            <li key={book.title} className="flex items-baseline justify-between gap-3 border-b border-dashed pb-2 text-sm last:border-0">
              <span className="mark font-medium">{book.title}</span>
              <span className="mark num">{book.price}</span>
            </li>
          ))}
        </ul>
      </div>
      <div className="-mt-3 ml-8 rounded-lg border-2 border-foreground bg-card text-sm shadow-lg sm:ml-16">
        <table className="w-full">
          <caption className="sr-only">Extracted rows</caption>
          <thead className="border-b bg-surface text-left">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">
                title
              </th>
              <th scope="col" className="px-3 py-2 font-semibold">
                price
              </th>
              <th scope="col" className="px-3 py-2 font-semibold">
                availability
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {BOOKS.map((book) => (
              <tr key={book.title}>
                <td className="px-3 py-2">{book.title}</td>
                <td className="num px-3 py-2">{book.price}</td>
                <td className="px-3 py-2 text-muted-foreground">{book.stock}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <figcaption className="sr-only">Highlighted values on the page become rows in a table.</figcaption>
    </figure>
  );
}
