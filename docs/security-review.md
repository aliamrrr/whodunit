# Security review

Date: 25 December 2026. Scope: all the code of version 1, its dependencies and the local page. Method: reading every file, trying each attack for real, static analysis with Bandit and Ruff, and `pip-audit` for the packages.

Every flaw below was reproduced before it was fixed. Each fix has a test that replays the attack.

## Who is trusted

![Trust boundaries](images/trust.svg)

The text written by the model is treated as hostile. So is every request that reaches the local server, because any web page open in the same browser can send one.

## What was found

| # | Severity | Flaw in version 1 | Fix in version 2 |
|---|---|---|---|
| 1 | High | A patch could read any file on the computer, `.env` included. `#` was banned, but its old spelling `%:` was not, and the compiler's error quoted the file back to the model | Forbidden spellings, plain ASCII only, and errors that quote nothing but the case files |
| 2 | High | A firmware patch could write "success" itself and be accepted as a repair | No new code may touch the verdict, and corrupted data must still be caught |
| 3 | High | A patch that emptied the test was accepted as a repair of the test | Three corrupted bytes must each be noticed by the patched test |
| 4 | Medium | A driver that copied memory with the processor passed for a repaired DMA driver | The data must have been delivered by the peripheral itself |
| 5 | Medium | The JSON package `orjson` has published memory flaws and no fixed release | Removed from the main install, see below |
| 6 | Medium | Compilers and simulators inherited the whole environment, key included, with no memory limit | Clean environment, and limits on time, memory, file size and open files |
| 7 | Medium | The page and `/api/live` answered requests for any host name, which allows DNS rebinding | The `Host` header is checked on every route |
| 8 | Low | The key could be sent over plain http if the address was mistyped | https is required, except for this computer |
| 9 | Low | Traces and run files, which hold full prompts, could be read by other users of the computer | Files are created with private permissions, and keys are removed from traces |
| 10 | Low | Folder listings, server version and no security headers | A fixed list of files, no version, strict headers |
| 11 | Low | Malformed JSON or a wrong size crashed the request | Checked before reading, with a clean answer |
| 12 | Low | The page loaded a script and a font from other websites | Both are stored in `web/vendor`, and the page may contact nothing else |
| 13 | Low | Error details were shown in the page | Details stay in the terminal |
| 14 | Low | The page built HTML from the model's text, protected only by escaping | Text is only ever inserted as text |
| 15 | Info | Build folders were named with SHA-1 and written in place | SHA-256, and a finished folder is moved into place in one step |

No key was found in the code, the recordings, the traces or the page of version 1.

## A patch goes through four gates

![Four gates](images/patch-gates.svg)

The third flaw is worth a closer look, because it is specific to agents that repair tests. A test that always passes looks like a perfect repair. So each accepted repair is challenged: the first, middle and last bytes are corrupted in turn, and the test must point at the right one each time.

### Did the old flaws change the published results?

No. All the recorded repairs were checked again. The 77 whose text still matches the rewritten sources pass every new gate. The others were replayed on version 1 with an independent data check, and all delivered the right data. None used one of these shortcuts.

## Dependencies

`orjson` reached the project through Phoenix, the optional trace viewer. Five flaws were published in December 2026, with no fix from its author. The main install now depends on `meteorjson`, a corrected copy that LangGraph and LangSmith already require. Its authors promise fixes until 31 May 2027.

`requirements.lock` pins every package with its hash. `make audit` finds no known vulnerability in it. Phoenix still needs `orjson`, so it lives in its own environment, is off by default and listens on this computer only.

## Tests that replay the attacks

| File | What it covers |
|---|---|
| `tests/security/test_patch_attacks.py` | File reading, forged verdicts, emptied tests, processor copies, malformed datasheets |
| `tests/security/test_server.py` | Foreign hosts and origins, path tricks, headers, sizes, error messages |
| `tests/security/test_secrets.py` | Hidden keys, private files, clean child processes, limits |
| `tests/integration/test_full_investigation.py` | No hint reaches the model, no key reaches the traces |

## What remains

- The compiler and the simulator run as your own user. The limits stop runaway programs, but this is not a container. Run the project in one if you plan to accept patches from strangers.
- The page is made for one person on one computer. It has no accounts and must not be exposed to the internet.
- The case files and the sentence typed in the page are sent to Mistral.
- Anyone who has seen a key can use it. Replace a key that was ever pasted in a chat.
