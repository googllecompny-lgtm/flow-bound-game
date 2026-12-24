# Online, release and legal

Online work, store paperwork and legal items all have lead times, so they start during the prototype, not after the game is finished. These notes cover the online layer, ranked play and hosting, the Steam timeline, the legal checklist, version control, the release pipeline and the quality process.

## Online layer

- **Use the Online Subsystem,** the older of Unreal's two online layers. Steam support, Lyra's default set-up and the community plugins are built on it. Write session code once against it, so the provider is a configuration choice.
- **Steam only (simplest).** OnlineSubsystemSteam with the Steam Sockets plugin as the net driver, so player-hosted matches run over Steam Datagram Relay: no port forwarding, and players do not see each other's IP addresses. The free Advanced Sessions plugin exposes sessions, invites and friends to Blueprints.
- **More than one PC store, or cross-play later.** Epic Online Services for lobbies, sessions and peer-to-peer connections. Players sign in with their Steam identity, and no Epic account is needed for game services. Set relay control to force relays for public matches.
- **Decide before the online work starts.** The Epic Games Store requires multiplayer games to support cross-play between PC stores, so a Steam-only network layer cannot ship there. Check Epic's current store requirements.
- **Public builds never connect by raw IP address.** Player-hosted matches go through the platform relay, so the host's address is not exposed.
- **Testing.** Steam features do not work in ordinary Play-In-Editor. Test in Standalone or packaged builds with two Steam accounts on two machines. Valve's shared test app ID 480 is fine for first experiments; use your own app ID before any external test.
- **Identity** is the platform account only. Do not build an email-and-password system of your own.
- **Alpha matchmaking** is unranked. Quick match is a lobby or session search filtered by region and build number, and friends join by invite.

## Ranked play, later and only if the player count supports it

- **When.** Start only when playtests show enough players to fill a queue. As a rough guide, that is about 100 players in matches at the same time in one region. Below that, unranked lobbies with bots serve players better.
- **What it needs.** Steam and Epic Online Services give you identity, lobbies, relay, stats and leaderboard storage. They do not run a skill-based queue, start dedicated servers or compute ratings. Build or rent four pieces: a queue that pairs players by rating and region, a call that starts a match server, a result endpoint that only the dedicated server can call, and the rating update (Elo or Glicko-2 for 1v1, OpenSkill for teams).
- **Buy rather than build** the queue and the fleet manager where you can, for example PlayFab, AccelByte, Edgegap, Amazon GameLift Servers or the open-source Nakama. Check each vendor's current status first.
- **Effort.** Roughly three to five months for a team doing it for the first time.

## Dedicated server hosting

- The hosting market changed in 2026: Hathora closed its game hosting in May and Unity stopped running Multiplay in March, so older tutorials point at services that are gone or changed.
- Build the server for Linux and package it as a container, so it can move between providers.
- Options in December 2026 include Edgegap (pay per use, the lightest route for a small team), Amazon GameLift Servers, Gameye, Nitrado GameFabric, and rented machines running the open-source Agones.
- Choose a provider with DDoS protection, because dedicated servers are reached by public IP address.
- Rough cost: at Edgegap's list prices, a ten-minute 1v1 match is about 0.5 to 1.5 US cents. Replace this with your own measurement of CPU per match.

## Steam timeline

- **Open the Steamworks partner account when the prototype is networked.** It needs the legal name of a person or company, bank and tax details, and identity checks that can take days to weeks.
- **Pay the 100 US dollar fee** to get your own app ID.
- **Fixed waits.** Valve requires 30 days between paying the fee and releasing, and a public Coming Soon page for at least two weeks before release. The store page and then the build are each reviewed before going live. Allow two to three weeks for each review.
- **Steam Playtest** is a free feature attached to the main app, with sign-up from the store page and control over how many players are let in. Run the first closed tests with friends through keys, and the open playtest only after the store page is approved.

## Legal and store checklist

Start during the vertical slice and finish four weeks before the first public build. This checklist is not legal advice.

- [ ] **Owner.** Decide who legally owns the game: a company, or one named person. That owner signs the Steamworks agreement.
- [ ] **Ownership of the work.** Written IP assignment to the owner from every contributor, paid or unpaid.
- [ ] **Asset licence ledger.** One row per third-party item with its source, licence, proof of purchase and restrictions. Never use packs extracted from other games.
- [ ] **Title search** on the stores and in the trademark registers of your main markets (USPTO, EUIPO, WIPO Global Brand Database), in classes 9 and 41, including sound-alikes.
- [ ] **Lawyer review** of the title, store page and trailer before they go public, then a trademark application.
- [ ] **Privacy policy and EULA,** linked from the store page and the main menu, covering telemetry, crash reports, anti-cheat and a minimum age. With players in the EU or UK this is a legal requirement.
- [ ] **Steam content survey,** including the generative-AI section, which every game must answer and which is shown on the store page. Keep a log of every shipped asset that a generative tool produced.
- [ ] **Chat.** Ship the alpha without free-text or voice chat. Before enabling chat, add mute, block and report, and name who acts on reports.
- [ ] **Credits and licence notices** for Unreal Engine and every third-party component.

## Version control

- **Perforce P4** is free for up to 5 users and 20 workspaces on a server you host and back up yourselves, and a build machine counts toward the limits. It has the best editor integration and exclusive checkout of binary assets.
- **Git with LFS.** GitHub's Free and Pro plans include 10 GiB of LFS storage and 10 GiB of download a month; beyond that, storage and downloads are billed. Before any binary is committed, commit a `.gitattributes` that sends `*.uasset`, `*.umap` and source art to LFS and marks them lockable, because adding LFS rules afterwards means rewriting history. Use the open-source UEGitPlugin for in-editor locking.
- Either way, source `.blend` and texture files live in version control, and two people never edit the same Unreal asset at once.

## Release pipeline

- The build machine uploads every green nightly build to a private Steam branch. A playtest branch is promoted by hand after the weekly team playtest.
- Every build carries its changelist number: shown on the main menu, written into telemetry and crash reports, and used so that quick match only finds hosts on the same build.
- **Crash reporting is not automatic.** Include the Crash Reporter in the package, point it at a crash service such as Sentry or BugSplat, and have the build machine upload debug symbols. Force a crash in a packaged build and confirm the report arrives before the first outside playtest.
- Patch notes go out with every promoted build.

## Quality process

- **Rhythm.** One recorded team playtest a week on the nightly build, and an external playtest every four to six weeks from the vertical slice on. One person triages the bug tracker.
- **Definition of done for a move:** animation, effects, sound, icon, data row, tested at 120 ms, readable from 20 metres.
- **Budgets** set in pre-production and measured on the nightly build: frame time on the minimum PC, translucent overdraw per move, bandwidth per client, server CPU per match.
- **Balance** has one owner. Every match logs build number, elements, each move's uses, hits and damage, and the result. Change numbers at most once per test cycle and publish the changes. With two elements, a matchup win rate outside 45 to 55% over a few hundred matches is a reason to investigate.

---

Part of the build plan: [Plan](01-plan.md) · [Engineering notes](02-engineering-notes.md) · [Animation pipeline](03-animation-pipeline.md) · [Online, release and legal](04-online-release-legal.md) · [Review findings](appendix-review-findings.md)
