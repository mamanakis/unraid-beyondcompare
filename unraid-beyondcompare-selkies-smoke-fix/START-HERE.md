# Selkies plain HTTP smoke test fix

Apply to a checkout that already contains the Selkies migration. This fix changes only the smoke test and adds a small Python verifier and regression tests. It leaves the pinned lockfile, deployment settings, and existing noVNC outcomes unchanged.

From the root of your Git checkout, use the extracted patch (replace the absolute path):

```sh
git apply --check /path/to/extracted/selkies-smoke-fix.patch
git apply /path/to/extracted/selkies-smoke-fix.patch
python3 -m unittest discover -s tests -p 'test_selkies_plain_http.py' -v
```

Alternatively, copy the three paths under `updated-files/` to the same locations in the repository, including the hidden `.github` directory. Commit and push the fix on your PR branch and run CI again. If the failure was on `main`, merge the fix through the normal PR gate and rerun or dispatch the release on `main` if needed.

For Selkies only, a curl exit of 1 with no HTTP status triggers a second, credential-free request to the published loopback port. The fallback succeeds only for a complete fatal TLS alert and no additional data. Actual plaintext HTTP responses and malformed or truncated alerts still fail. This test targets port 3001 through its temporary published test mapping; it does not disable the separate internal listener on port 3000. Do not publish 3000.

Four focused regression tests and Bash/ShellCheck passed locally. Confirm the actual Selkies reply by rerunning GitHub's Docker smoke test.
