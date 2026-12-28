import { cn } from "@/lib/utils";

export interface WordDisplayProps {
  word: string | null;
  pattern: string | null;
  className?: string;
}

function WordCharacters({
  text,
  revealLetters,
}: {
  text: string;
  revealLetters: boolean;
}) {
  return (
    <span
      aria-hidden="true"
      className="inline-flex flex-wrap items-end justify-center gap-1"
    >
      {Array.from(text).map((character, index) => {
        if (character === " ") {
          return <span key={`${index}-space`} className="w-3" />;
        }
        if (character === "-") {
          return (
            <span
              key={`${index}-hyphen`}
              className="px-0.5 pb-0.5 font-display text-xl leading-none text-foreground sm:text-2xl"
            >
              -
            </span>
          );
        }
        const hidden = character === "_";
        return (
          <span
            // Revealing a letter changes the key so the fade-in replays.
            key={`${index}-${character}`}
            className={cn(
              "inline-flex h-8 min-w-5 items-end justify-center border-b-2 border-ink/70 px-0.5 pb-0.5 font-display text-xl leading-none font-bold text-foreground sm:h-9 sm:min-w-6 sm:text-2xl",
              revealLetters && !hidden && "animate-[letter-reveal_160ms_ease-out]"
            )}
          >
            {hidden ? "" : character}
          </span>
        );
      })}
    </span>
  );
}

export function WordDisplay({ word, pattern, className }: WordDisplayProps) {
  if (word !== null) {
    return (
      <div
        role="group"
        aria-label={`Word: ${word}`}
        className={cn("flex items-center justify-center", className)}
      >
        <WordCharacters text={word} revealLetters={false} />
      </div>
    );
  }

  if (pattern !== null) {
    const spokenPattern = pattern.replace(/_/g, " blank ");
    return (
      <div
        role="group"
        aria-label={`Word: ${spokenPattern}`}
        className={cn("flex items-center justify-center", className)}
      >
        <WordCharacters text={pattern} revealLetters />
      </div>
    );
  }

  return <div aria-hidden="true" className={cn("min-h-8", className)} />;
}
