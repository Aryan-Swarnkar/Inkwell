# Inkwell (working title)

## Overview

Inkwell is a real-time multiplayer drawing and guessing game, a better version of skribbl.io. Players join a room, take turns drawing a secret word while everyone else guesses it in chat, and score points for fast, correct guesses. It is for groups of friends (private rooms) and strangers (public quick-play). It improves on skribbl.io with a calmer ad-free interface, better drawing tools, stronger fairness and moderation, and optional accounts with stats, leaderboards and saved word packs.

This is also a learning project: realtime systems, server-authoritative state machines, concurrency, auth and production deployment. The "why" of each decision is recorded in `progress-tracker.md`.

## Goals

1. Anyone can type a nickname and be playing in a public room in under 10 seconds, with no account.
2. A host can create a private room, share a link or code, and friends can join.
3. A full game (lobby, N rounds, every player draws each round, final results) runs without desync across 2 to 12 players.
4. The server owns all game state. A modified client cannot cheat on score, word, turn, or timer.
5. Every player sees the same drawing within about 150 ms on a normal connection, including players who join mid-turn.
6. A logged-in user gets persistent stats, a leaderboard rank, and reusable custom word packs.
7. Abuse is handled: spam is rate-limited, profanity is filtered, griefers can be vote-kicked, and repeat offenders can be banned.
8. The whole stack runs from one `docker compose up` on a single VPS.

## Core User Flow

1. Visitor opens the home page, enters a nickname (or signs in with Clerk).
2. Visitor clicks Quick Play (joins an open public room) or Create Room (private).
3. Host of a private room sets room settings and shares the room link or code. Friends join with a nickname.
4. Everyone sees the lobby: player list, settings, host controls.
5. Host starts the game (minimum 2 players).
6. Each turn: the drawer is shown 3 word choices and picks one (auto-picked on timeout).
7. The drawer draws. Guessers see blanks for the word, with letters revealed at timed intervals, and guess in chat.
8. A correct guess scores points (faster = more), is hidden from chat, and marks that player as having guessed. A near-miss shows a "close" hint to that player only.
9. The turn ends when everyone has guessed or time runs out. The word is revealed and turn scores are shown. Players can thumbs-up the drawing.
10. Turns rotate until every player has drawn once per round, for the configured number of rounds.
11. Final results show the podium and scores. Logged-in players have stats updated. The room returns to the lobby.

## Features

### Rooms and Lobby

- Private rooms with a share link and short code.
- Public quick-play that places a player in an open public room or creates one.
- Host-configurable settings: players 2-12 (default 8), rounds 2-10 (default 3), draw time 30-180 s (default 80), 3 word choices.
- Lobby with player list, host controls, kick.

### Game Engine

- Server-authoritative state machine: lobby, choosing word, drawing, turn end, game end.
- Word system: built-in English list, host custom words per room, saved word packs for logged-in users.
- Speed-based scoring; drawer earns points per correct guesser.
- Hints: word length as blanks, timed random letter reveals decided by the server.
- Turn results with drawing thumbs-up.

### Drawing

- Brush, eraser, color palette, brush sizes.
- Fill bucket, undo, clear.
- Shapes: line, rectangle, circle.
- Touch and pen pressure support.
- Vector stroke syncing, with full replay for late joiners and reconnects.

### Social and Safety

- Chat with correct guesses hidden and near-miss hints.
- Chat rate limit and profanity filter.
- Host kick and vote-kick.
- Reports. Auto-ban for repeat offenders: temporary by session token and IP for guests, permanent for accounts.
- Reconnect: a disconnected player's slot is held about 60 s; if the drawer disconnects the turn is skipped.

### Accounts and Stats

- Optional Clerk login.
- Profile stats: games played, wins, total points, best-drawings count (thumbs-up count).
- Global and weekly leaderboards.
- Saved custom word packs.

## Scope

### In Scope

Everything under Features above, for desktop and mobile web, English only.

### Out of Scope

- Friends list, invites, direct messages.
- Saved drawings gallery or drawing export.
- Multiple languages.
- Voice or video chat.
- Spectator mode.
- Native mobile apps.
- Payments, ads, monetisation.
- Multi-server scaling and Redis (the code is prepared for it, but it is not built in v1).
- Admin dashboard (moderation is automatic plus host/vote tools).

## Success Criteria

1. A guest can go from the home page to drawing or guessing in a public room in under 10 seconds.
2. 8 players can finish a 3-round game with no desync of scores, turns, timer or canvas.
3. A guest who joins mid-turn sees the complete current drawing.
4. A guesser's browser never receives the secret word before the turn ends, apart from letters the server has revealed (verified by inspecting WebSocket traffic).
5. A client that sends forged messages (fake score, drawing out of turn, guessing as drawer) is rejected.
6. A player who loses connection for under 60 s can rejoin with their score intact.
7. A logged-in user's stats and word packs persist across sessions.
8. `docker compose up` on a fresh VPS serves the full game over HTTPS.
