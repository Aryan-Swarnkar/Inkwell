import { RoomPage } from "@/components/lobby/room-page";

// The room code is request data; allow navigation to block while it streams.
export const instant = false;

export default async function RoomRoutePage({
  params,
}: {
  params: Promise<{ code: string }>;
}) {
  const { code } = await params;

  return <RoomPage code={code.toUpperCase()} />;
}
