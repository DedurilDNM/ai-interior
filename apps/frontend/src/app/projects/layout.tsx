export default function ProjectsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <>
      <nav className="bg-white border-b px-6 py-4 flex items-center justify-between">
        <a href="/" className="text-xl font-bold text-gray-900">
          AXON
        </a>
        <a
          href="/projects/new"
          className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700"
        >
          + New Project
        </a>
      </nav>
      <main className="max-w-6xl mx-auto px-6 py-8">{children}</main>
    </>
  );
}
