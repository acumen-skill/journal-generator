# Release Checklist

Use this checklist before every public GitHub release. All commands run locally and do not install, delete, publish, or contact external services.

## Repository scope

- [ ] Confirm the repository root is `journal-generator`, not a parent workspace.
- [ ] Confirm the repository name is `journal-generator`.
- [ ] Confirm `LICENSE` is MIT and names `acumenBear` as the copyright holder.
- [ ] Confirm the release contains no installer, registry, self-update, telemetry, or silent network code.
- [ ] Review every staged path with `git diff --cached --name-only` before committing.

## Privacy and rights

- [ ] Run `python3 scripts/security_scan.py .` and require zero findings.
- [ ] Confirm no developer username, personal directory, original workspace name, access token, API key, or private key is present.
- [ ] Confirm user photos and generated previews are not staged unless their owner explicitly approved public redistribution.
- [ ] Confirm all committed examples are synthetic or have a documented redistribution license.
- [ ] Confirm no proprietary fonts are included.

## Structure and dependencies

- [ ] Run `python3 scripts/validate.py` and require `validation passed`.
- [ ] Confirm `skills/journal-generator/SKILL.md` contains only `name` and `description` in frontmatter.
- [ ] Confirm the Skill directory name matches `journal-generator`.
- [ ] Confirm root and Skill-local requirement files are identical.
- [ ] Confirm Pillow installation works from `skills/journal-generator/requirements.txt` after copying only the Skill directory.
- [ ] If advertising HEIC/HEIF support, test with `requirements-heif.txt` installed.

## Functional verification

- [ ] Run `python3 -m unittest discover -s tests -v` and require all tests to pass.
- [ ] Generate and inspect an `S` layout at 3:4.
- [ ] Generate and inspect a `checklist` layout at 3:4.
- [ ] Generate and inspect at least one 9:16 output.
- [ ] Confirm generated PNGs contain the `journal-generator=1` metadata marker.
- [ ] Confirm a photo path outside the material directory is rejected.
- [ ] Confirm the GitHub Actions matrix is green on Linux, macOS, and Windows.

## Documentation

- [ ] Confirm GitHub displays the English `README.md` by default and that it links to `README.zh-CN.md`.
- [ ] Confirm the English and Simplified Chinese READMEs link to each other.
- [ ] Confirm README installation paths match current Codex and Claude Code conventions.
- [ ] Confirm README explains that the Agent performs image understanding and copywriting while Python performs layout only.
- [ ] Confirm README documents both layouts, both ratios, `--config`, optional HEIC support, and font fallback.
- [ ] Confirm README displays both authorized English preview images.
- [ ] Test one Chinese request and one English request; confirm captions follow the request language naturally.
- [ ] Confirm English lines wrap between words rather than inside ordinary words.
- [ ] Confirm known limitations are stated without overstating cross-platform or vision capabilities.

## GitHub release

- [ ] Create the GitHub repository from this directory only.
- [ ] Set a concise description and relevant topics such as `agent-skills`, `codex`, `claude-code`, `journal`, and `pillow`.
- [ ] Keep the default branch as `main` and enable branch protection when appropriate.
- [ ] Push only after reviewing the staged file list and the complete staged diff.
- [ ] Create a semantic version tag such as `v0.1.0`.
- [ ] Publish release notes covering features, installation, tested environments, optional dependencies, and known limitations.
- [ ] Re-run all quality gates from a clean clone before marking a release stable.
