"use client";

import {
  Brush,
  Eraser,
  PaintBucket,
  Palette,
  Pencil,
  Send,
  Shapes,
  Timer,
  Trophy,
  Undo2,
  Users,
  type LucideIcon,
} from "lucide-react";
import { useState, type ReactNode } from "react";

import { AppDialog } from "@/components/shell/app-dialog";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { DialogClose } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

interface ColorToken {
  name: string;
  token: string;
  usage: string;
}

interface TypeStyle {
  label: string;
  className: string;
  sample: string;
}

const COLOR_TOKENS: ColorToken[] = [
  { name: "Tabletop", token: "--bg-base", usage: "Page background" },
  { name: "Paper", token: "--bg-surface", usage: "Canvas, cards" },
  { name: "Raised", token: "--bg-raised", usage: "Dialogs" },
  { name: "Ink", token: "--text-primary", usage: "Primary text" },
  { name: "Muted ink", token: "--text-muted", usage: "Muted text" },
  { name: "Border", token: "--border-default", usage: "Default border" },
  { name: "Strong border", token: "--border-strong", usage: "Emphasis border" },
  { name: "Accent", token: "--accent-primary", usage: "Vermilion accent" },
  { name: "Accent hover", token: "--accent-hover", usage: "Accent on hover" },
  { name: "Accent text", token: "--accent-contrast", usage: "Text on accent" },
  { name: "Success", token: "--state-success", usage: "Correct guess" },
  { name: "Error", token: "--state-error", usage: "Errors" },
  { name: "Warning", token: "--state-warning", usage: "Low timer" },
  { name: "Focus ring", token: "--ring", usage: "Focus outline" },
];

const INK_TOKENS: { name: string; token: string }[] = [
  { name: "Black", token: "--ink-1" },
  { name: "Graphite", token: "--ink-2" },
  { name: "White", token: "--ink-3" },
  { name: "Red", token: "--ink-4" },
  { name: "Orange", token: "--ink-5" },
  { name: "Yellow", token: "--ink-6" },
  { name: "Green", token: "--ink-7" },
  { name: "Teal", token: "--ink-8" },
  { name: "Blue", token: "--ink-9" },
  { name: "Purple", token: "--ink-10" },
  { name: "Pink", token: "--ink-11" },
  { name: "Brown", token: "--ink-12" },
];

const FONT_FAMILIES: {
  name: string;
  token: string;
  usage: string;
  className: string;
}[] = [
  {
    name: "Bricolage Grotesque",
    token: "--font-display",
    usage: "Headings, word blanks, big numbers",
    className: "font-display text-xl font-bold",
  },
  {
    name: "Instrument Sans",
    token: "--font-sans",
    usage: "UI text",
    className: "font-sans text-xl font-medium",
  },
  {
    name: "Geist Mono",
    token: "--font-mono",
    usage: "Room codes, scores, timers",
    className: "font-mono text-xl",
  },
];

const TYPE_SCALE: TypeStyle[] = [
  {
    label: "40 px, display 700",
    className: "font-display text-4xl font-bold",
    sample: "Room results",
  },
  {
    label: "28 px, display 700",
    className: "font-display text-2xl font-bold",
    sample: "Waiting for 2 more players",
  },
  {
    label: "20 px, sans 500",
    className: "text-xl font-medium",
    sample: "Drawing tools",
  },
  {
    label: "16 px, sans 400",
    className: "text-base",
    sample: "Type a nickname to join the room.",
  },
  {
    label: "14 px, sans 500",
    className: "text-sm font-medium",
    sample: "Rounds: 3, draw time: 80 s",
  },
  {
    label: "12 px, sans 400",
    className: "text-xs",
    sample: "Disconnected slots are held for 60 s.",
  },
  {
    label: "mono, tabular numbers",
    className: "font-mono text-base tabular-nums",
    sample: "K7M2QX   01:20   1,240",
  },
];

const RADII: { className: string; label: string; usage: string }[] = [
  {
    className: "rounded-md",
    label: "rounded-md, 6 px",
    usage: "Inline and small UI",
  },
  {
    className: "rounded-lg",
    label: "rounded-lg, 10 px",
    usage: "Cards and panels",
  },
  {
    className: "rounded-xl",
    label: "rounded-xl, 14 px",
    usage: "Modals and canvas sheet",
  },
];

const ICONS: { icon: LucideIcon; label: string }[] = [
  { icon: Pencil, label: "Pencil" },
  { icon: Eraser, label: "Eraser" },
  { icon: Brush, label: "Brush" },
  { icon: PaintBucket, label: "Fill" },
  { icon: Palette, label: "Palette" },
  { icon: Shapes, label: "Shapes" },
  { icon: Undo2, label: "Undo" },
  { icon: Timer, label: "Timer" },
  { icon: Users, label: "Players" },
  { icon: Send, label: "Send" },
  { icon: Trophy, label: "Trophy" },
];

const BUTTON_ICONS: { icon: LucideIcon; label: string }[] = [
  { icon: Pencil, label: "Pencil" },
  { icon: Eraser, label: "Eraser" },
  { icon: Palette, label: "Palette" },
  { icon: Undo2, label: "Undo" },
];

const PLAYERS = [
  "Aarav",
  "Mira",
  "Theo",
  "Ines",
  "Kofi",
  "Lena",
  "Sana",
  "Ravi",
  "June",
  "Otto",
  "Nadia",
  "Pavel",
];

function Section({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="space-y-4">
      <h2 className="font-display text-2xl font-bold">{title}</h2>
      {children}
    </section>
  );
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-3 rounded-lg border border-border bg-card p-4">
      <h3 className="text-sm font-medium text-foreground">{title}</h3>
      {children}
    </div>
  );
}

export default function DesignPage() {
  const [dialogOpen, setDialogOpen] = useState(false);

  return (
    <main className="flex-1 bg-background text-foreground">
      <div className="mx-auto max-w-5xl space-y-12 px-6 py-12">
        <header className="space-y-2">
          <h1 className="font-display text-4xl font-bold">Design system</h1>
          <p className="text-sm text-muted-foreground">
            Temporary preview of the Inkwell tokens, type, and components.
            Removed before deploy.
          </p>
        </header>

        <Section title="Colors">
          <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {COLOR_TOKENS.map((color) => (
              <li
                key={color.token}
                className="rounded-md border border-border bg-card p-3"
              >
                <div
                  className="h-12 rounded-md border border-border"
                  style={{ backgroundColor: `var(${color.token})` }}
                />
                <p className="mt-2 text-sm font-medium">{color.name}</p>
                <p className="font-mono text-xs text-muted-foreground">
                  {color.token}
                </p>
                <p className="text-xs text-muted-foreground">{color.usage}</p>
              </li>
            ))}
          </ul>
        </Section>

        <Section title="Drawing palette">
          <p className="text-sm text-muted-foreground">
            Used only inside the canvas color picker.
          </p>
          <ul className="grid grid-cols-3 gap-4 sm:grid-cols-6">
            {INK_TOKENS.map((ink) => (
              <li key={ink.token} className="space-y-2">
                <div
                  className="h-12 rounded-md border border-[var(--border-strong)]"
                  style={{ backgroundColor: `var(${ink.token})` }}
                />
                <div>
                  <p className="text-sm font-medium">{ink.name}</p>
                  <p className="font-mono text-xs text-muted-foreground">
                    {ink.token}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </Section>

        <Section title="Typography">
          <div className="grid gap-4 sm:grid-cols-3">
            {FONT_FAMILIES.map((font) => (
              <div
                key={font.token}
                className="rounded-lg border border-border bg-card p-4"
              >
                <p className={font.className}>{font.name}</p>
                <p className="mt-2 font-mono text-xs text-muted-foreground">
                  {font.token}
                </p>
                <p className="text-xs text-muted-foreground">{font.usage}</p>
              </div>
            ))}
          </div>
          <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-card">
            {TYPE_SCALE.map((row) => (
              <li
                key={row.label}
                className="flex flex-wrap items-baseline justify-between gap-4 px-4 py-3"
              >
                <p className={row.className}>{row.sample}</p>
                <p className="font-mono text-xs text-muted-foreground">
                  {row.label}
                </p>
              </li>
            ))}
          </ul>
        </Section>

        <Section title="Radius">
          <div className="grid gap-4 sm:grid-cols-3">
            {RADII.map((radius) => (
              <div
                key={radius.className}
                className="rounded-lg border border-border bg-card p-4"
              >
                <div
                  className={cn(
                    "h-16 border border-[var(--border-strong)] bg-background",
                    radius.className
                  )}
                />
                <p className="mt-2 text-sm font-medium">{radius.usage}</p>
                <p className="font-mono text-xs text-muted-foreground">
                  {radius.label}
                </p>
              </div>
            ))}
          </div>
        </Section>

        <Section title="Shadow">
          <div className="max-w-sm rounded-xl border border-border bg-card p-6 shadow-paper">
            <p className="font-display text-xl font-bold">Paper sheet</p>
            <p className="mt-2 text-sm text-muted-foreground">
              One soft, warm shadow. Used on the canvas sheet and dialogs only.
            </p>
            <p className="mt-4 font-mono text-xs text-muted-foreground">
              shadow-paper
            </p>
          </div>
        </Section>

        <Section title="Components">
          <div className="space-y-4">
            <Block title="Button">
              <div className="flex flex-wrap items-center gap-3">
                <Button className="rounded-md px-3 hover:bg-accent-hover">
                  Primary
                </Button>
                <Button variant="secondary" className="rounded-md px-3">
                  Secondary
                </Button>
                <Button variant="outline" className="rounded-md px-3">
                  Outline
                </Button>
                <Button variant="ghost" className="rounded-md px-3">
                  Ghost
                </Button>
                <Button variant="destructive" className="rounded-md px-3">
                  Destructive
                </Button>
                <Button variant="link" className="rounded-md">
                  Link
                </Button>
                <Button variant="outline" className="gap-2 rounded-md px-3">
                  <Undo2 aria-hidden="true" />
                  Undo
                </Button>
              </div>
            </Block>

            <div className="grid gap-4 sm:grid-cols-2">
              <Block title="Input">
                <div className="grid max-w-sm gap-2">
                  <label
                    htmlFor="design-nickname"
                    className="text-sm font-medium"
                  >
                    Nickname
                  </label>
                  <Input
                    id="design-nickname"
                    placeholder="What should we call you?"
                    className="rounded-md px-3"
                  />
                </div>
              </Block>
              <Block title="Textarea">
                <div className="grid max-w-sm gap-2">
                  <label
                    htmlFor="design-custom-words"
                    className="text-sm font-medium"
                  >
                    Custom words
                  </label>
                  <Textarea
                    id="design-custom-words"
                    placeholder="One word per line"
                    className="rounded-md px-3"
                  />
                </div>
              </Block>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <Block title="Card">
                <Card className="max-w-sm rounded-lg ring-border">
                  <CardHeader>
                    <CardTitle>Room settings</CardTitle>
                    <CardDescription>
                      Waiting for 2 more players.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="text-muted-foreground">
                    Rounds 3, draw time 80 s, up to 8 players.
                  </CardContent>
                  <CardFooter className="text-xs text-muted-foreground">
                    Only the host can change these.
                  </CardFooter>
                </Card>
              </Block>
              <Block title="Tabs">
                <Tabs defaultValue="lobby" className="max-w-sm">
                  <TabsList variant="line">
                    <TabsTrigger
                      value="lobby"
                      className="px-3 text-muted-foreground"
                    >
                      Lobby
                    </TabsTrigger>
                    <TabsTrigger
                      value="players"
                      className="px-3 text-muted-foreground"
                    >
                      Players
                    </TabsTrigger>
                    <TabsTrigger
                      value="settings"
                      className="px-3 text-muted-foreground"
                    >
                      Settings
                    </TabsTrigger>
                  </TabsList>
                  <TabsContent
                    value="lobby"
                    className="text-sm text-muted-foreground"
                  >
                    The room code and share link sit here.
                  </TabsContent>
                  <TabsContent
                    value="players"
                    className="text-sm text-muted-foreground"
                  >
                    Everyone in the room, with scores once the game starts.
                  </TabsContent>
                  <TabsContent
                    value="settings"
                    className="text-sm text-muted-foreground"
                  >
                    Rounds, draw time, and custom words. The host edits these.
                  </TabsContent>
                </Tabs>
              </Block>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <Block title="ScrollArea">
                <ScrollArea className="h-32 w-full max-w-56 rounded-lg border border-border bg-background">
                  <ul className="space-y-2 p-4">
                    {PLAYERS.map((player) => (
                      <li key={player} className="text-sm">
                        {player}
                      </li>
                    ))}
                  </ul>
                </ScrollArea>
              </Block>
              <Block title="AppDialog">
                <Button
                  variant="outline"
                  className="rounded-md px-3"
                  onClick={() => setDialogOpen(true)}
                >
                  Open dialog
                </Button>
                <AppDialog
                  open={dialogOpen}
                  onOpenChange={setDialogOpen}
                  title="Leave the room?"
                  description="Your slot is held for 60 s. You can rejoin with the same room code."
                  footer={
                    <>
                      <DialogClose asChild>
                        <Button variant="outline" className="rounded-md px-3">
                          Stay
                        </Button>
                      </DialogClose>
                      <DialogClose asChild>
                        <Button className="rounded-md px-3 hover:bg-accent-hover">
                          Leave room
                        </Button>
                      </DialogClose>
                    </>
                  }
                />
              </Block>
            </div>
          </div>
        </Section>

        <Section title="Icons">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-border bg-card p-4">
              <p className="text-sm font-medium">Inline, h-4 w-4</p>
              <ul className="mt-3 grid grid-cols-2 gap-3">
                {ICONS.map(({ icon: Icon, label }) => (
                  <li
                    key={label}
                    className="flex items-center gap-2 text-sm text-muted-foreground"
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{label}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-lg border border-border bg-card p-4">
              <p className="text-sm font-medium">In buttons, h-5 w-5</p>
              <div className="mt-3 flex flex-wrap gap-3">
                {BUTTON_ICONS.map(({ icon: Icon, label }) => (
                  <Button
                    key={label}
                    variant="outline"
                    className="gap-2 rounded-md px-3"
                  >
                    <Icon className="size-5" aria-hidden="true" />
                    {label}
                  </Button>
                ))}
              </div>
            </div>
          </div>
        </Section>
      </div>
    </main>
  );
}
