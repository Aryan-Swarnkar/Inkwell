import { NicknameForm } from "@/components/shell/nickname-form";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col">
      <div className="mx-auto grid w-full max-w-6xl flex-1 grid-cols-1 content-center items-center gap-12 px-6 py-12 md:grid-cols-2 md:gap-16 md:py-16">
        <div className="flex flex-col gap-8">
          <div className="space-y-4">
            <h1 className="font-display text-2xl font-bold text-balance text-foreground sm:text-4xl">
              A shared sketchbook for drawing and guessing.
            </h1>
            <p className="max-w-md text-base text-pretty text-muted-foreground">
              Type a nickname to join a quick game or open a private room.
            </p>
          </div>
          <NicknameForm />
        </div>
        {/* Reserved for the future home visual moment. */}
        <div aria-hidden="true" className="hidden md:block" />
      </div>
    </main>
  );
}
