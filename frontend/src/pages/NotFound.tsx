import { Link } from "react-router-dom";

const NotFound = () => (
  <main className="flex min-h-screen items-center justify-center bg-background">
    <div className="text-center">
      <h1 className="mb-4 text-4xl font-bold">404</h1>
      <p className="mb-4 text-xl text-muted-foreground">This page doesn't exist.</p>
      <Link to="/" className="text-primary underline hover:text-primary/90">
        Back to Scrapable
      </Link>
    </div>
  </main>
);

export default NotFound;
