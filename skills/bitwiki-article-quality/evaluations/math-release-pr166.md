# Hidden control and math release replay, PR #166

The historical [broken commit](https://github.com/bitwikiorg/wiki-content/commit/b134225f091a0a942e6e05c8277abf6a3b249958) contains two U+0008 characters (bytes `08`) where Repeated game/Technical intended `\beta` (bytes `5c 62 65 74 61`). The [repair](https://github.com/bitwikiorg/wiki-content/commit/9158ff84641e9d931bde3f738f0b2ce5c7f1aa8f) restores both tokens. The exact writer responsible for interpreting the escape is not established here.

| Check | Scope and outcome |
|---|---|
| Byte gate, failing | `33f88c3 → b134225`: canonical checker exit 1, 225 changed wikitext paths, two findings in Repeated game/Technical line 9 at columns 99 and 185. |
| Byte gate, repaired | `b134225 → 9158ff8`: exit 0, 14 checked paths, no findings. `33f88c3 → 0901085`: exit 0, 285 checked paths, no findings. |
| Index gate | Staged exact bad blob and wrote the real fix only to the working copy in a disposable Git repo; the existing gate still rejected both hidden bytes. Restaging the fixed blob passed. |
| Optional local TeX | KaTeX 0.16.47, strict mode: broken example 9/11 (blocks 3 and 4 rejected), fixed 11/11; at `0901085`, Observability/Technical 16/16 and System identification/Technical 9/9. Render bodies came from exact Git bytes, not copied pretty text. |
| Evidence projections and native runtime | No workbench graph/ledger queries or native Math engine were run as part of this math gate. Their prior/independent receipts are separate. |

```sh
PYTHONDONTWRITEBYTECODE=1 python skills/bitwiki-article-quality/evaluations/test_math_release_gate.py -v
```

## Optional local renderer probe

Use an already available KaTeX Node entry file from a trusted local environment. This probe does not install a dependency. Set `KATEX_ENTRY` to that file's absolute path, then extract the chosen exact private/local Git blobs into scratch JSON. An intentional bad input has exit 1; unavailable engine or extraction is not a pass. This bounded extractor is for plain literal math bodies in these examples, not a replacement for MediaWiki parsing or template expansion.

```sh
git show '9158ff8:Main/Repeated game/Technical.mediawiki' |
  python -c 'import json,re,sys; print(json.dumps(re.findall(r"<math\b[^>]*>(.*?)</math>", sys.stdin.read(), re.S)))' |
  node --input-type=module -e '
    import fs from "node:fs";
    import {pathToFileURL} from "node:url";
    const mod = await import(pathToFileURL(process.env.KATEX_ENTRY));
    const engine = mod.default ?? mod;
    const tex = JSON.parse(fs.readFileSync(0, "utf8"));
    if (!tex.length) throw Error("No literal <math> bodies extracted");
    const rejected = [];
    for (const [i, body] of tex.entries()) {
      try { engine.renderToString(body, {strict: "error", throwOnError: true, trust: false}); }
      catch (error) { rejected.push([i + 1, error.message]); }
    }
    console.log(JSON.stringify({version: engine.version, tested: tex.length, rejected}));
    process.exitCode = Number(rejected.length > 0);'
```

Repeat with `b134225` as a negative control. See [KaTeX rendering options](https://katex.org/docs/options.html). A successful output here is **isolated KaTeX rendering**, not native MediaWiki Math verification or mathematical proof.
