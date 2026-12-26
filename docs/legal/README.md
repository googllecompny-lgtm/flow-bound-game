# Legal records

This folder holds the project's legal paperwork that can live in a repository. On 25 December 2026 it holds one thing: the record for free third-party art.

| File | What it is |
| --- | --- |
| `README.md` | This file: what each free asset source allows, in the source's own words, and what follows for this project |
| [asset-licence-ledger.md](asset-licence-ledger.md) | The asset licence ledger the build plan's legal checklist asks for. Generated; do not edit by hand |
| `ledger/*.csv` | The ledger's data, one file per source. Edit these (or let `tools/assets/pin_candidates.py` write them), then run `python3 tools/assets/make_ledger.py` |

**This is a record of what was read, by whom and when. It is not legal advice.** It was written by an AI assistant, not by a lawyer. Before the game is sold, a person on the team should open the pages named below in a browser and confirm that the quoted sentences are still there. Terms change; every quotation below carries its date.

A few terms used below:

- **CC0** (Creative Commons Zero, written `CC0-1.0` in the tools) is a public-domain dedication: the author gives up copyright as far as the law allows, so the work may be copied, changed and sold without asking and without credit.
- An **API** is an address a program talks to instead of a web page made for people.
- A **User-Agent** is the name a program gives when it asks a server for something.
- **robots.txt** is a small file in which a website tells automated programs which parts they may visit.
- A **manifest** is this project's list of third-party files: where each came from, its exact size and its fingerprint (sha256). See `Art/ThirdParty/README.md`.

## Summary

| Source | Licence of the assets | May this project use them commercially? | May our tools download automatically? | State on 25 December 2026 |
| --- | --- | --- | --- | --- |
| ambientCG | CC0, stated on every page of the site | Yes, by the site's own statement | Yes by its robots.txt. **But the cloud machine's network blocks the host the files come from** | Nothing downloaded. 10 candidates wait for one host to be allowed, or for any team machine |
| Poly Haven | CC0, stated on its licence page and per asset | Yes, by its licence page and its API terms | **Only with a User-Agent that names the project.** This project has no name yet, and sessions may not send one | Nothing downloaded. 8 candidates (18 files) wait for the team |
| Kenney | Believed CC0, **not read in this session** | To be confirmed by the person who downloads | **No.** Its robots.txt turns automated programs away | Nothing downloaded. 4 candidates wait for a person with a browser |

**So on 25 December 2026 the ledger has no rows from these three sources, and no third-party file is in use.** Each source is blocked for a different reason, none of them a licence problem. The shortlist is kept as "candidates" (`tools/assets/candidates/*.json`); a candidate becomes a manifest item and a ledger row when its file is downloaded and measured ("pinned").
| Quaternius | See the animation survey (`Art/AnimLibrary/`), which is a separate piece of work | | | Not covered here |

The tools enforce the third and fourth columns: `tools/assets/source_policy.json` lists, per download host, whether the tools may fetch on their own (`auto`), only with a project-naming User-Agent (`identify`), or never (`manual`). The manifest checker also refuses any item whose licence is not `CC0-1.0`.

## What CC0 does not cover

CC0 removes copyright claims by the author. It does not clear trade marks, product designs or the likeness of real people or places that might appear in a photograph. The shortlist was chosen to avoid the question: plain ground and wall surfaces and skies, with no signs, logos, products or people. Keep it that way, and look at each texture before it ships.

The text of CC0 itself is at <https://creativecommons.org/publicdomain/zero/1.0/legalcode>. That site cannot be reached from a cloud session, so the deed is not quoted here.

## ambientCG

**What was read**

1. The statement at the foot of the home page <https://ambientcg.com/> and of every asset page, for example <https://ambientcg.com/a/Concrete034>. Read on 25 December 2026:

   > "Are the assets really free for any purpose? Yes. All assets are released under the Creative Commons CC0 license, making them free to use without attribution - even in commercial circumstances. See the License page."

   The same sentence was checked by program on the saved copy of each shortlisted item's own page, fetched on 25 December 2026. Each candidate repeats it with the page it was read on, and carries it into its ledger row when it is pinned.

2. <https://ambientcg.com/robots.txt>, read on 25 December 2026 (the server dates the file 4 April 2026). In full:

   > "User-agent: \*
   > Allow: /
   >
   > User-agent: \*
   > Disallow: /hx/
   >
   > Sitemap: https://ambientCG.com/sitemap.xml"

**What was not read**

- The full licence page. <https://ambientcg.com/license> forwards to `https://docs.ambientcg.com/license/`, a host a cloud session cannot reach. The same is true of the site's legal page (`docs.ambientcg.com/legal`) and of the documentation of its API.
- Because the API's documentation could not be read, **the tools do not use ambientCG's API.** They request only the download links that each asset page shows to every visitor, of the form `https://ambientcg.com/get?file=<name>.zip`.

**What follows**

- Use in a commercial game, changes, and shipping the textures inside the game are allowed by the quoted statement. No credit is required. A credit line is still good manners and is suggested in the shortlist document.
- Automated download is not restricted by robots.txt outside `/hx/`, which the tools never touch. The fetch tool asks for one file at a time, pauses between files and backs off when a server is busy.
- **Nothing could be downloaded on 25 December 2026.** Every download link forwards to a second host, `acg-download.struffelproductions.com`, and the cloud machine's network settings do not allow that host. This is a setting of the session's environment, not a rule of ambientCG. Once the host is allowed (or on any team machine), `python3 tools/assets/pin_candidates.py --source ambientcg` pins all ten candidates.
- The pages do not name an author, so the candidates record the author as "ambientCG".
- **For a person on the team:** open <https://ambientcg.com/license> in a browser once and add its key sentence here with the date.

## Poly Haven

**What was read.** Poly Haven keeps its terms and its website's text in public repositories on GitHub, which is where they were read on 25 December 2026.

1. The API terms of service, <https://github.com/Poly-Haven/Public-API/blob/master/ToS.md>, as of the commit of 23 December 2026 (`ff96508`):

   > "While our 3D assets themselves are published under the CC0 license, and the code for this API is licensed as AGPL, access to this API through our servers (api.polyhaven.com) is covered separately by these terms of service."

   > "2.1. Free for Everyone: The API is free to access and use by anyone - individuals, organizations, and companies alike - for any purpose, including commercial use, at no charge. There is no non-commercial restriction and no commercial license requirement for basic API access."

   > "2.4. Requirements: When using the API inside your software, website or service, all API calls must be made with a unique "Referer" header or user-agent that matches your software name, such that we can track all the requests from your app together."

   > "2.5. Attribution: This clause applies only to use of the live API service - it does not apply to the CC0 assets themselves once downloaded or self-hosted. CC0 assets carry no attribution requirement whatsoever, now or ever. However, if you use the live API inside your software, website, or service to surface Poly Haven content, you must make it clear to your users where that content comes from."

   > "2.6. Acceptable Use Policy: Engaging in any activity that disrupts, interferes with, or degrades the performance of the API or the experience of other users is prohibited."

2. The same repository's README:

   > "Every request needs a `User-Agent` header with the name of your app or project."

3. Poly Haven's note for automated tools, <https://github.com/Poly-Haven/polyhaven.com/blob/master/public/llms.txt> (published on the website as `polyhaven.com/llms.txt`), as of 25 December 2026:

   > "Send a User-Agent (or Referer) header that names your app or project, so we can group requests from the same software. Our API terms require this. [...] Use the real details of the project you're working on. `MyApp`, `asset-fetch`, `curl`, `node`, `python-requests`, a bare `Mozilla/5.0` and other generic names don't tell us who is calling."

   > "If you want lists of assets, their metadata or their download links, please use the API rather than scraping the site."

4. The asset licence page <https://polyhaven.com/license>, read as its source text in the website's repository (`public/locales/en/license.json`), 25 December 2026:

   > "Our assets are all licensed as CC0, which is effectively Public Domain even in jurisdictions that do not support the Public Domain."

   > "You can use our assets for any purpose, including commercial work."

   > "You do not need to give credit or attribution when using them (although it is appreciated)."

   > "You can redistribute them, share them around, include them when sharing your own work, or even in a product you sell."

5. A list of 86 assets that Poly Haven publishes in the API repository (`bl_repo/_v1/assets-00000.json`, its catalogue for Blender's online asset library). Every entry carries `"license": "CC0 - Public Domain"`, its author and its page. All Poly Haven candidates on the shortlist were chosen from that list, so their names, authors and licence line were read without calling the API.

**What was not read**

- The website's own terms of service. The licence page loads them from the API. The note for automated tools describes them: "explicitly forbids web scraping or data mining, use the API instead".
- No asset list, file list or file was requested from `api.polyhaven.com` or `dl.polyhaven.org` for this shortlist. (One request for `api.polyhaven.com/robots.txt` was made early on 25 December, before the terms had been read; the answer was "not found", with a header pointing to the terms quoted above.)

**What follows**

- Commercial use is allowed twice over: by the assets' CC0 licence and by clause 2.1 of the API terms.
- **The download route is closed to a cloud session for now.** The terms want every request to carry a name that identifies the project. Sessions on this repository must not put the project's name in any request, the project's real name has not been chosen, and the tools' neutral default name, `asset-fetch`, is named by Poly Haven as one that does not count. So nothing was downloaded, and the tools refuse Poly Haven's hosts until a project-naming User-Agent is set (`tools/assets/README.md` says how).
- **For the team, after the code name is chosen:** decide the User-Agent, for example `<CodeName>-asset-fetch/0.1 (<link to the project or a contact address>; game art pipeline)`, then pin the candidates with one command (see `docs/art/cc0-asset-shortlist.md`). The direct file addresses in the candidates file follow Poly Haven's published pattern but have never been requested; the pin step reports any that are wrong.
- Clause 2.5 (credit) is about software that shows Poly Haven's library to its users through the live API. A game that ships downloaded textures is not that, by the clause's own first sentence. An optional credit line is suggested in the shortlist document all the same.
- Poly Haven's download host answered "521" (server not reachable) to one robots.txt request on 25 December; it publishes no robots.txt there that we could read.

## Kenney

**What was read.** Only <https://kenney.nl/robots.txt>, on 25 December 2026 at 08:00 UTC (the server dates the file 21 December 2026). The parts that matter:

> "User-agent: GPTBot
> User-agent: ChatGPT-User
> [...]
> User-agent: ClaudeBot
> User-agent: Claude-User
> User-agent: Claude-SearchBot
> User-agent: anthropic-ai
> User-agent: Claude-Web
> [...]
> Disallow: /"

> "User-agent: \*
> Disallow: /assets/
> Disallow: /download/
> Disallow: /download-link/
> Disallow: /downloads/
> Disallow: /files/"

**What follows**

- The first block asks AI assistants, this one by name, to stay off the whole site. The second asks every automated program to stay off the asset pages and the download addresses. Both are respected: once robots.txt had been read, **no page and no file was requested from kenney.nl**, and the tools mark the host `manual`, which means they never contact it. (Twenty minutes earlier, a connection test by the session had fetched one pack page, "Prototype Textures". It shows that the page exists; it was not used for this record.)
- Because the site could not be read, **Kenney's licence statement is not quoted here.** Kenney's packs are widely known to be CC0 and to carry a `License.txt` file inside each download, but that is general knowledge, not something this session read. It must be confirmed by the person who downloads.
- **For a person on the team:** the four Kenney candidates are listed in `tools/assets/candidates/kenney.json` and in the shortlist document. Download each in a web browser, read the licence line on the pack's page and the `License.txt` inside the archive, and pin the file with `pin_candidates.py --file ... --evidence "..."`. The tool then records the size, the fingerprint and your quotation in the manifest and the ledger. The exact commands are in `docs/art/cc0-asset-shortlist.md`.
- If the licence text turns out to be anything other than CC0, do not pin the pack; record it here instead.

## MakeHuman (base mesh, targets, skeleton, weights)

Read on 26 December 2026 in the project's own repository, `github.com/makehumancommunity/makehuman`, commit `a8bc2d54ff0ac92e78ff71431b1023eda42bf482`, file `LICENSE.md`.

- The data is CC0. The assets are "any data contributing to the graphical output of MakeHuman", among them "The base mesh and proxies", "Targets and modifiers" and "Textures", and:

  > "These assets have been released under CC0 1.0 Universal. In summary this means that to the fullest extent possible, it is the intention of the MakeHuman project that anyone can do whatever they want with it."

- What is made from it is ours:

  > "the MakeHuman project makes no claim whatsoever over output such as: Exports to files (FBX, OBJ, DAE, MHX2...) [...] Graphical data generated via scripting or plugins"

- **The program itself is AGPL.** This project uses the data files only. It must not copy, import or run MakeHuman's Python code.
- Assets from MakeHuman's community site can have other licences. Only what is in that repository is covered here.
- How it is fetched: a Git clone of that commit into `Art/ThirdParty/_cache/makehuman/`, which Git ignores.

## Rules that follow for everyone

1. Only CC0 material, and only from the sources listed here. A new source needs its terms read and quoted in this file first, and a rule in `tools/assets/source_policy.json`.
2. Nothing taken from another game, ever: no extracted models, textures, sounds, fonts or interface art.
3. Third-party files are not committed. They are listed in a manifest and fetched into `Art/ThirdParty/_cache/`, which Git ignores.
4. Every manifest item has a ledger row and every ledger row a manifest item. `python3 tools/assets/make_ledger.py --check` fails otherwise; run it before every commit that touches either.
5. When an asset is first used in the game, update the `used_for` cell of its ledger row.
6. Material made with generative tools is not third-party CC0 material and does not belong in this ledger. The build plan asks for a separate log of it.

## What was checked and what was not

- Checked on 25 December 2026: the quotations above, against saved copies of the pages and files named; that every ambientCG candidate's own page carries the CC0 sentence; that the ledger and the manifests agree (`make_ledger.py`).
- Not checked: ambientCG's full licence page and API documentation; Poly Haven's website terms; anything on kenney.nl; the CC0 legal text; whether any shortlisted texture shows something protected by a right other than copyright (no file could be downloaded, so none has been looked at at full size).
- Not done: advice from a lawyer.
