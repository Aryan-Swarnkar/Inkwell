import Link from "next/link";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { WS_CLOSE_CODES } from "@/lib/messages";

export function StateCard({
  title,
  description,
  status = false,
  children,
}: {
  title: string;
  description: string;
  status?: boolean;
  children?: ReactNode;
}) {
  return (
    <main className="flex flex-1 flex-col items-center justify-center px-4 py-12 sm:px-6">
      <Card
        className="w-full max-w-md gap-0 rounded-lg py-0 ring-border"
        role={status ? "status" : undefined}
        aria-live={status ? "polite" : undefined}
      >
        <div className="space-y-4 p-6 text-center">
          <h1 className="font-display text-2xl font-bold text-balance text-foreground">
            {title}
          </h1>
          <p className="text-base text-pretty text-muted-foreground">
            {description}
          </p>
          {children ?? (
            <Button asChild variant="outline" className="rounded-md px-3">
              <Link href="/">Back home</Link>
            </Button>
          )}
        </div>
      </Card>
    </main>
  );
}

export function ConnectingState() {
  return (
    <StateCard
      title="Connecting"
      description="Opening the room…"
      status
    />
  );
}

export function RoomNotFoundState() {
  return (
    <StateCard
      title="Room not found"
      description="This room does not exist or has closed."
    />
  );
}

export function RoomFullState() {
  return (
    <StateCard
      title="Room is full"
      description="This room has reached its player limit. Try again in a moment or start a new room."
    />
  );
}

export function KickedState() {
  return (
    <StateCard
      title="You were removed from this room"
      description="You can join another room from the home page."
    />
  );
}

export function ConnectionClosedState({
  closeCode,
}: {
  closeCode: number | null;
}) {
  let description =
    "The connection was lost. Reload the page to try reconnecting.";
  if (closeCode === WS_CLOSE_CODES.UNAUTHORIZED) {
    description = "Your session has ended. Reload the page and join again.";
  } else if (closeCode === WS_CLOSE_CODES.REPLACED) {
    description = "This room was opened in another tab.";
  } else if (closeCode === WS_CLOSE_CODES.IDLE_TIMEOUT) {
    description = "The connection timed out. Reload the page to try reconnecting.";
  }

  return <StateCard title="Connection lost" description={description} />;
}
