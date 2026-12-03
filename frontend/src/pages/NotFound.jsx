import { Link } from "react-router-dom";
import PageHeader from "../components/PageHeader";

export default function NotFound() {
  return (
    <div className="page">
      <PageHeader title="Page not found" description="That page doesn't exist." />
      <Link className="btn" to="/">
        Back to dashboard
      </Link>
    </div>
  );
}
