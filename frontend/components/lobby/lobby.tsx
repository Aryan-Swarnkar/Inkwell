import { Card, CardContent } from "@/components/ui/card";
import { ShareBar } from "@/components/lobby/share-bar";
import { PlayerList } from "@/components/lobby/player-list";
import { SettingsPanel } from "@/components/lobby/settings-panel";
import { StartButton } from "@/components/lobby/start-button";
import type { RoomStatePayload, SettingsPatch } from "@/lib/messages";

export interface LobbyProps {
  room: RoomStatePayload;
  isHost: boolean;
  updateSettings: (patch: SettingsPatch) => Promise<void>;
  kickPlayer: (sid: string) => Promise<void>;
  startGame: () => Promise<void>;
}

export function Lobby({
  room,
  isHost,
  updateSettings,
  kickPlayer,
  startGame,
}: LobbyProps) {
  return (
    <main className="flex flex-1 flex-col items-center px-4 pt-8 pb-12 sm:px-6 md:pt-12">
      <div className="w-full max-w-3xl">
        {/* Reserved clear area for the future 3D lobby visuals. */}
        <div aria-hidden="true" className="h-24 sm:h-32" />
        <Card className="overflow-visible rounded-lg py-0 ring-border">
          <CardContent className="space-y-8 p-6 md:p-8">
            <ShareBar code={room.code} />

            <div className="grid gap-8 md:grid-cols-2">
              <PlayerList
                players={room.players}
                hostSid={room.host_sid}
                you={room.you}
                isHost={isHost}
                maxPlayers={room.settings.max_players}
                onKick={kickPlayer}
              />

              <section
                aria-labelledby="settings-heading"
                className="space-y-4"
              >
                <h2
                  id="settings-heading"
                  className="text-base font-medium text-foreground"
                >
                  Room settings
                </h2>
                <SettingsPanel
                  settings={room.settings}
                  isHost={isHost}
                  locked={false}
                  onChange={updateSettings}
                />
              </section>
            </div>

            <StartButton
              isHost={isHost}
              playerCount={room.players.length}
              onStart={startGame}
            />
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
