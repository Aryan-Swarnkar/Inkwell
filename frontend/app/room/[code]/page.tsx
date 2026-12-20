// The room code is request data; allow navigation to block while it streams.
export const instant = false;

export default async function RoomPlaceholderPage({
  params,
}: {
  params: Promise<{ code: string }>;
}) {
  const { code } = await params;

  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-2 px-6 py-12 text-center">
      <h1 className="font-mono text-2xl break-all text-foreground">{code}</h1>
      <p className="text-base text-muted-foreground">Lobby coming soon</p>
    </main>
  );
}
