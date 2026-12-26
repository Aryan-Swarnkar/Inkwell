"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { JoinRoomForm } from "@/components/lobby/join-room-form";
import { RoomNotFoundState } from "@/components/lobby/room-closed";
import { RoomView } from "@/components/lobby/room-view";
import { getRoomInfo, RoomRequestError, type RoomInfo } from "@/lib/rooms";
import { getSession, SessionRequestError } from "@/lib/session";

type RoomPageState =
  | { kind: "checking" }
  | { kind: "not_found" }
  | { kind: "error"; message: string }
  | { kind: "join"; info: RoomInfo }
  | { kind: "room"; info: RoomInfo };

export function RoomPage({ code }: { code: string }) {
  const [state, setState] = useState<RoomPageState>({ kind: "checking" });
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    let active = true;

    async function load() {
      setState({ kind: "checking" });
      try {
        const info = await getRoomInfo(code);
        const session = await getSession();
        if (!active) {
          return;
        }
        if (session === null) {
          setState({ kind: "join", info });
        } else {
          setState({ kind: "room", info });
        }
      } catch (error) {
        if (!active) {
          return;
        }
        if (
          error instanceof RoomRequestError &&
          (error.code === "room_not_found" || error.status === 404)
        ) {
          setState({ kind: "not_found" });
          return;
        }
        const message =
          error instanceof RoomRequestError ||
          error instanceof SessionRequestError
            ? error.message
            : "Could not open this room. Try again.";
        setState({ kind: "error", message });
      }
    }

    void load();
    return () => {
      active = false;
    };
  }, [code, retryToken]);

  if (state.kind === "checking") {
    return (
      <main className="flex flex-1 items-center justify-center px-6 py-12">
        <p role="status" className="text-sm text-muted-foreground">
          Checking room…
        </p>
      </main>
    );
  }

  if (state.kind === "not_found") {
    return <RoomNotFoundState />;
  }

  if (state.kind === "error") {
    return (
      <main className="flex flex-1 flex-col items-center justify-center px-6 py-12 text-center">
        <div className="max-w-md space-y-4">
          <h1 className="font-display text-2xl font-bold text-foreground">
            Could not open this room
          </h1>
          <p className="text-base text-pretty text-muted-foreground">
            {state.message}
          </p>
          <Button
            type="button"
            onClick={() => setRetryToken((token) => token + 1)}
            className="rounded-md px-3 hover:bg-accent-hover"
          >
            Try again
          </Button>
        </div>
      </main>
    );
  }

  if (state.kind === "join") {
    return (
      <main className="flex flex-1 flex-col items-center px-6 py-12">
        <div className="w-full max-w-md space-y-6">
          <div className="space-y-1">
            <p className="text-sm text-muted-foreground">Room code</p>
            <h1 className="font-mono text-2xl font-bold break-all text-foreground">
              {state.info.code}
            </h1>
          </div>
          <Card className="rounded-lg ring-border">
            <CardHeader>
              <CardTitle>Join this room</CardTitle>
              <CardDescription>
                Pick a nickname to join the room.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <JoinRoomForm
                onJoined={() =>
                  setState((current) =>
                    current.kind === "join"
                      ? { kind: "room", info: current.info }
                      : current
                  )
                }
              />
            </CardContent>
          </Card>
        </div>
      </main>
    );
  }

  return <RoomView code={state.info.code} />;
}
