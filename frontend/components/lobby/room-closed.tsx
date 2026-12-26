import Link from "next/link";

import { Button } from "@/components/ui/button";

function ClosedPanel({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <main className="flex flex-1 flex-col items-center justify-center px-6 py-12 text-center">
      <div className="max-w-md space-y-4">
        <h1 className="font-display text-2xl font-bold text-foreground">
          {title}
        </h1>
        <p className="text-base text-pretty text-muted-foreground">
          {description}
        </p>
        <Button asChild variant="outline" className="rounded-md px-3">
          <Link href="/">Back home</Link>
        </Button>
      </div>
    </main>
  );
}

export function RoomNotFoundState() {
  return (
    <ClosedPanel
      title="Room not found"
      description="This room does not exist or has closed."
    />
  );
}

export function RoomFullState() {
  return (
    <ClosedPanel
      title="Room is full"
      description="This room has reached its player limit. Try again in a moment or start a new room."
    />
  );
}

export function ConnectionClosedState({
  closeCode,
}: {
  closeCode: number | null;
}) {
  let description = "Reload the page to rejoin the room.";
  if (closeCode === 4001) {
    description = "Your session has ended. Reload the page and join again.";
  } else if (closeCode === 4006) {
    description = "This room was opened in another tab.";
  } else if (closeCode === 1001) {
    description = "The connection timed out. Reload the page to rejoin.";
  }

  return <ClosedPanel title="Connection closed" description={description} />;
}
