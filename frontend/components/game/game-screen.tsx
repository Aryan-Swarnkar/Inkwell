"use client";

import { DrawingRound } from "@/components/canvas/drawing-round";
import { ChatPanel, ChatSheet } from "@/components/chat/chat-panel";
import { CanvasSheet } from "@/components/game/canvas-sheet";
import { PlayerListPanel } from "@/components/game/player-list-panel";
import { PlayerStrip } from "@/components/game/player-strip";
import { Podium } from "@/components/game/podium";
import { TopBar } from "@/components/game/top-bar";
import { TurnEndOverlay } from "@/components/game/turn-end-overlay";
import { WordChoice } from "@/components/game/word-choice";
import type { CanvasController } from "@/lib/canvas/use-canvas-sync";
import type { RoomPhase, RoomStatePayload } from "@/lib/messages";
import type { ChatState } from "@/lib/use-chat";
import { useRemainingMs } from "@/lib/use-countdown";
import type { GameState } from "@/lib/use-game";

export interface GameScreenProps {
  room: RoomStatePayload;
  game: GameState;
  chat: ChatState;
  canvas: CanvasController;
  onPickWord: (index: number) => void;
  onSendMessage: (text: string) => boolean;
  onThumbsUp: () => void;
}

/**
 * Snap the countdown to the step used for spoken announcements so the live
 * region changes at phase changes and every 10 seconds, never every second.
 */
function announcementSeconds(
  phase: RoomPhase,
  remainingMs: number | null
): number | null {
  if (remainingMs === null) {
    return null;
  }
  const step = phase === "choosing_word" ? 5 : 10;
  const secondsLeft = Math.max(0, Math.ceil(remainingMs / 1000));
  return Math.ceil(secondsLeft / step) * step;
}

function buildAnnouncement(
  phase: RoomPhase,
  drawerName: string,
  word: string | null,
  secondsLeft: number | null
): string {
  const timeCopy =
    secondsLeft === null
      ? ""
      : secondsLeft === 0
        ? ", time is up"
        : `, ${secondsLeft} seconds left`;

  switch (phase) {
    case "choosing_word":
      return `${drawerName} is choosing a word${timeCopy}`;
    case "drawing":
      return `${drawerName} is drawing${timeCopy}`;
    case "turn_end":
      return word !== null
        ? `Turn ended. The word was ${word}.`
        : "Turn ended.";
    case "game_end":
      return "Game ended.";
    default:
      return "";
  }
}

export function GameScreen({
  room,
  game,
  chat,
  canvas,
  onPickWord,
  onSendMessage,
  onThumbsUp,
}: GameScreenProps) {
  const remainingMs = useRemainingMs(game.endsAtMs, game.serverOffsetMs);
  const chatMutedRemainingMs = useRemainingMs(
    chat.mutedUntilMs,
    chat.mutedServerOffsetMs
  );
  const drawer =
    room.players.find((player) => player.sid === game.drawerSid) ?? null;
  const drawerName = drawer?.nickname ?? "Someone";
  const isDrawer = game.drawerSid !== null && game.drawerSid === room.you;
  const hasGuessed = game.guessed.has(room.you);
  const announcement = buildAnnouncement(
    game.phase,
    drawerName,
    game.word,
    announcementSeconds(game.phase, remainingMs)
  );
  const chatPlaceholder =
    game.phase === "drawing"
      ? isDrawer || hasGuessed
        ? "Chat with players who guessed"
        : "Type your guess"
      : "Say something";
  const chatPanelProps = {
    entries: chat.entries,
    placeholder: chatPlaceholder,
    mutedRemainingMs: chatMutedRemainingMs,
    inputError: chat.inputError,
    guessFeedback: chat.guessFeedback,
    onSend: onSendMessage,
  };

  return (
    <main className="flex flex-1 flex-col">
      <TopBar
        round={game.round}
        totalRounds={game.totalRounds}
        remainingMs={game.phase === "game_end" ? null : remainingMs}
        word={game.word}
        pattern={game.pattern}
      />

      <p className="sr-only" aria-live="polite" aria-atomic="true">
        {announcement}
      </p>

      <div className="mx-auto grid w-full max-w-[1440px] flex-1 grid-cols-1 content-start gap-4 px-4 pt-4 pb-20 sm:px-6 lg:grid-cols-[15rem_minmax(0,1fr)_20rem] lg:pb-4">
        <aside aria-label="Players and scores" className="hidden lg:block">
          <PlayerListPanel
            players={room.players}
            drawerSid={game.drawerSid}
            guessed={game.guessed}
            scores={game.scores}
          />
        </aside>

        <section className="flex min-w-0 flex-col gap-4">
          <PlayerStrip
            players={room.players}
            drawerSid={game.drawerSid}
            guessed={game.guessed}
            scores={game.scores}
          />

          {game.phase === "game_end" && game.ranking !== null ? (
            <Podium ranking={game.ranking} remainingMs={remainingMs} />
          ) : game.phase === "drawing" || game.phase === "turn_end" ? (
            <DrawingRound
              key={game.turnKey ?? "drawing"}
              readOnly={game.phase !== "drawing" || !isDrawer}
              ariaLabel={`Drawing canvas. ${announcement}`}
              canvas={canvas}
              overlay={
                game.phase === "turn_end" ? (
                  game.turnResult !== null ? (
                    <TurnEndOverlay
                      turnResult={game.turnResult}
                      players={room.players}
                      isDrawer={isDrawer}
                      thumbsCount={game.thumbsCount}
                      thumbsVoted={game.thumbsVoted}
                      onThumbsUp={onThumbsUp}
                    />
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      Next turn coming up.
                    </p>
                  )
                ) : undefined
              }
            />
          ) : (
            <CanvasSheet ariaLabel={`Drawing canvas. ${announcement}`}>
              {game.phase === "choosing_word" ? (
                <WordChoice
                  choices={game.choices}
                  drawerName={drawerName}
                  isDrawer={isDrawer}
                  remainingMs={remainingMs}
                  onPick={onPickWord}
                />
              ) : null}
              {game.phase === "game_end" ? (
                <p className="text-sm text-muted-foreground">Game ended.</p>
              ) : null}
            </CanvasSheet>
          )}

          {game.phase !== "drawing" && game.phase !== "turn_end" ? (
            <div aria-hidden="true" className="h-12 shrink-0" />
          ) : null}
        </section>

        <aside
          aria-label="Chat"
          className="hidden min-h-0 max-h-[calc(100svh-10rem)] flex-col overflow-hidden rounded-lg bg-paper ring-1 ring-border lg:flex"
        >
          <div className="shrink-0 border-b border-border px-4 py-3">
            <h2 className="text-sm font-medium text-foreground">Chat</h2>
          </div>
          <ChatPanel {...chatPanelProps} />
        </aside>
      </div>

      <ChatSheet {...chatPanelProps} />
    </main>
  );
}
