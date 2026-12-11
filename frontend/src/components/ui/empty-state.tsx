export function EmptyState({
  title,
  detail,
  children,
}: {
  title: string;
  detail: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="card entree px-6 py-14 text-center">
      <h2 className="titre-section">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-muted">{detail}</p>
      {children && <div className="mt-6 flex flex-wrap justify-center gap-3">{children}</div>}
    </div>
  );
}
