# Stage 2 early rule audit, group 1 (Ecosystems, Versions) on 78f6e2a

This is not the gate. The service was started from source in a fresh clone (`%TEMP%ev-c10-s2-g1-78f6e2a\stage-2`) on port 18471 with a new data folder, through Popen, and stopped by its PID. The probe is a black box written from spec/stage-2.md, sections Ecosystems and Versions, read against DECISIONS.md (R2-a for null and "", and the literal wren rule). No product code was opened. Script: `stage-2-raw/audit-g1/g1_probe.py`. Raw output: `g1-78f6e2a.out`.

**Result: 67 checks, 0 failed.** No failure went to the Builder.

How order is observed: a range `[a .. b)` is accepted (201) only when a is older than b, and the reversed range must be 422 (§3, "When both are versions, `introduced` is older than `fixed`"). The same version is observed in two ways: the range must be 422 both ways, and releasing b after a must give `409 already_released`.

The first run had 3 failures, all faults of mine: the probe used the package name `B`, which §3 forbids (`^[a-z0-9]…`), and G6c failed because of it. I replaced it with `0b` and reran. The first run is kept as `g1-78f6e2a-run1-probe-fault.out`.

| Spec sentence | Checks |
|---|---|
| "Without it, the package is in `plain`. Any other value is `422 validation_failed`." + R2-a | G1a-d, G2 (8 values: npm, "", null, 1, Plain, HERON, ["heron"], " heron"; each on a release, an advisory and a scan entry) |
| "A package is its ecosystem and its name together … A deployment may run both." | G3a-e |
| "Every record that names a package carries its ecosystem beside it" | G4 |
| "in order of ecosystem name, then package name, each compared as a string" | G5, G5b |
| "`GET /exposures` takes one more optional query parameter, `ecosystem` … Any other value is `422`" | G6a-d |
| The four grammars (plain §3, wren, heron, crane) + "a number … at most 9 digits and no leading zero" | G7a-d |
| The four orders (wren rule 3 read literally, per DECISIONS) | G8a-d (32 pairs) |
| "or is longer than 64 characters, is `422 validation_failed`" | G9 |
| "every rule about a released version means the same version, not the same text" | G10a-j (already_released, unknown_release) |
| "Records keep a version as the request that gave it wrote it" | G11a-c (release, ranges on POST and GET, deployment packages, exposure version) |

Weak spot: G6c had only one heron exposure, so `after` returned an empty page. Paging with the filter gets a fuller check at the rule audit.

## Each check: input and expected (left), observed (note) and result

| # | Check (input → expected), observed | Result |
|---|---|---|
| G1a | release without ecosystem is plain 201 {"release": {"ecosystem": "plain", "package": "libd", "version": "1.0.0", "day": 0}} | PASS |
| G1b | advisory without ecosystem is plain 201 {"advisory": {"advisory_id": "AD", "ecosystem": "plain", "package": "libd", "ranges": [{"introduced": null, "fixed": "2.0.0"}], "severity": 50, "likelihood": 10, "published_day": 0, "exploited_day": n | PASS |
| G1c | scan entry without ecosystem is plain 200 [{'ecosystem': 'plain', 'package': 'libd', 'version': '1.0.0'}] | PASS |
| G1d | explicit plain is the same package as no ecosystem 409 already_released | PASS |
| G2 | any other ecosystem value (incl. null, "") is 422 on release, advisory, scan entry 8 values x 3 places refused | PASS |
| G3a | libz released in wren, crane, plain and heron: four packages [201, 201, 201, 201] | PASS |
| G3b | a deployment may run wren libz and crane libz 200 {"deployment": {"deployment_id": "d2", "team_id": "t1", "criticality": 2, "windows": [0, 1, 2, 3, 4, 5, 6], "packages": [{"ecosystem": "crane", "package": "libz", "version": "1.0.0"}, {"ecosystem": "wren", "package": "libz", "version": "1.0.0"}], "la | PASS |
| G3c | an advisory on wren libz opens nothing on crane libz AW exposures [('d2', 'wren')] | PASS |
| G3d | unknown_release judged in the package's ecosystem (heron 1.0.0 = released heron 1.0) 200 None | PASS |
| G3e | wren text 1.0 is not a wren version -> 422 422 validation_failed | PASS |
| G4 | release, advisory, deployment packages, exposure carry ecosystem beside package {'release': 'wren', 'advisory': 'wren', 'deployment package': 'crane', 'exposure': 'plain'} | PASS |
| G5 | packages in order of ecosystem, then name, as strings [('crane', 'z'), ('heron', 'a'), ('plain', '0b'), ('plain', 'a'), ('plain', 'b'), ('wren', 'a')] | PASS |
| G5b | the same order on GET /deployments [('crane', 'z'), ('heron', 'a'), ('plain', '0b'), ('plain', 'a'), ('plain', 'b'), ('wren', 'a')] | PASS |
| G6a | ?ecosystem=X lists exactly X's exposures, in order {'plain': 1, 'wren': 1, 'heron': 1, 'crane': 1} | PASS |
| G6b | ?ecosystem= empty, unknown, wrong case -> 422 (R2-a) [] | PASS |
| G6c | ecosystem works with limit and after 1 heron; limit=1 has_more False | PASS |
| G6d | a team may filter its own 200 | PASS |
| G7a | plain grammar (§3) 3 accepted, 8 refused as expected | PASS |
| G7b | wren grammar 9 accepted, 11 refused as expected | PASS |
| G7c | heron grammar 11 accepted, 14 refused as expected | PASS |
| G7d | crane grammar 10 accepted, 11 refused as expected | PASS |
| G8a | plain 1.9.0 < 1.10.0 plain: [1.9.0 .. 1.10.0) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0-alpha < 1.0.0-alpha.beta wren: [1.0.0-alpha .. 1.0.0-alpha.beta) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0-alpha.beta < 1.0.0-alpha.1 wren: [1.0.0-alpha.beta .. 1.0.0-alpha.1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0-alpha.1 < 1.0.0-beta wren: [1.0.0-alpha.1 .. 1.0.0-beta) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0-beta.2 < 1.0.0-beta.11 wren: [1.0.0-beta.2 .. 1.0.0-beta.11) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0-rc.1 < 1.0.0 wren: [1.0.0-rc.1 .. 1.0.0) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0 < 1.0.1-0 wren: [1.0.0 .. 1.0.1-0) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0-Z < 1.0.0-a wren: [1.0.0-Z .. 1.0.0-a) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8b | wren 1.0.0-alpha < 1.0.0-alpha.0 wren: [1.0.0-alpha .. 1.0.0-alpha.0) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0.dev0 < 1.0a1 heron: [1.0.dev0 .. 1.0a1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0a1 < 1.0a2 heron: [1.0a1 .. 1.0a2) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0a9 < 1.0b1 heron: [1.0a9 .. 1.0b1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0b1 < 1.0rc1 heron: [1.0b1 .. 1.0rc1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0rc1 < 1.0 heron: [1.0rc1 .. 1.0) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0 < 1.0.post1 heron: [1.0 .. 1.0.post1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0.post1 < 1.0.post2 heron: [1.0.post1 .. 1.0.post2) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 9.9 < 1!0.1 heron: [9.9 .. 1!0.1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0.0.0.9 < 1.1 heron: [1.0.0.0.9 .. 1.1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.2 < 1.10 heron: [1.2 .. 1.10) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8c | heron 1.0.post9 < 1.0.1.dev0 heron: [1.0.post9 .. 1.0.1.dev0) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0~rc1 < 1.0 crane: [1.0~rc1 .. 1.0) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0 < 1.0a crane: [1.0 .. 1.0a) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0a < 1.0.1 crane: [1.0a .. 1.0.1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0.1 < 1.0+b crane: [1.0.1 .. 1.0+b) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0~~ < 1.0~ crane: [1.0~~ .. 1.0~) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 9.9 < 1:0.1 crane: [9.9 .. 1:0.1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.2 < 1.2-1 crane: [1.2 .. 1.2-1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0~rc1-1 < 1.0-1 crane: [1.0~rc1-1 .. 1.0-1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.9 < 1.10 crane: [1.9 .. 1.10) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0A < 1.0a crane: [1.0A .. 1.0a) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.0-1~ < 1.0-1 crane: [1.0-1~ .. 1.0-1) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G8d | crane 1.a < 1.+ crane: [1.a .. 1.+) -> 201 ; reversed -> 422 validation_failed (want 201, 422) | PASS |
| G9 | 64 characters accepted, 65 refused (wren, heron, crane; plain cannot reach 64) {'wren': [64, 65], 'crane': [64, 65], 'heron': [64, 65]} | PASS |
| G10a | heron 1.0 = 1.0.0 heron: range [1.0 .. 1.0.0) -> 422 (want 422); release 1.0 -> 201, then 1.0.0 -> 409 already_released (want 409 already_released) | PASS |
| G10b | heron 0!2.0 = 2.0.0.0.0 heron: range [0!2.0 .. 2.0.0.0.0) -> 422 (want 422); release 0!2.0 -> 201, then 2.0.0.0.0 -> 409 already_released (want 409 already_released) | PASS |
| G10c | wren build metadata ignored wren: range [1.0.0+a .. 1.0.0+b) -> 422 (want 422); release 1.0.0+a -> 201, then 1.0.0+b -> 409 already_released (want 409 already_released) | PASS |
| G10d | wren 1.0.0-rc.1+x = 1.0.0-rc.1 wren: range [1.0.0-rc.1+x .. 1.0.0-rc.1) -> 422 (want 422); release 1.0.0-rc.1+x -> 201, then 1.0.0-rc.1 -> 409 already_released (want 409 already_released) | PASS |
| G10e | crane 1.2 = 1.2-0 crane: range [1.2 .. 1.2-0) -> 422 (want 422); release 1.2 -> 201, then 1.2-0 -> 409 already_released (want 409 already_released) | PASS |
| G10f | crane 0:1.2 = 1.2 crane: range [0:1.2 .. 1.2) -> 422 (want 422); release 0:1.2 -> 201, then 1.2 -> 409 already_released (want 409 already_released) | PASS |
| G10g | crane 1.010 = 1.10 crane: range [1.010 .. 1.10) -> 422 (want 422); release 1.010 -> 201, then 1.10 -> 409 already_released (want 409 already_released) | PASS |
| G10h | crane 1.0-00 = 1.0 crane: range [1.0-00 .. 1.0) -> 422 (want 422); release 1.0-00 -> 201, then 1.0 -> 409 already_released (want 409 already_released) | PASS |
| G10i | unknown_release by the same version: heron 2.0.0.0 known, 2.0.1 unknown 200; 409 unknown_release | PASS |
| G10j | plain libz 1.0.0 again is already_released (plain is its own package) 409 already_released | PASS |
| G11a | release keeps its text {"release": {"ecosystem": "heron", "package": "libk", "version": "3.0.0.0", "day": 0}} | PASS |
| G11b | ranges as published (POST and GET) [{"introduced": "1.0.0", "fixed": "3.0"}, {"introduced": "0!4", "fixed": null}] / [{"introduced": "1.0.0", "fixed": "3.0"}, {"introduced": "0!4", "fixed": null}] | PASS |
| G11c | deployment packages and exposure version as the scan wrote them [{'ecosystem': 'heron', 'package': 'libk', 'version': '1.5.0'}] [{'deployment_id': 'd3', 'advisory_id': 'AK', 'ecosystem': 'heron', 'package': 'libk', 'version': '1.5.0', 'opened_day': 0, 'fix_by': 90, 'exploited': False, 'overdue': False}] | PASS |
