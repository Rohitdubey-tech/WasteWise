// The page title lives in the top bar; this row carries the page's description
// and any page-level controls.
export default function PageHeader({ description, children }) {
  if (!description && !children) return null;
  return (
    <div className="page-header">
      {description && <p>{description}</p>}
      {children && <div className="page-header-actions">{children}</div>}
    </div>
  );
}
