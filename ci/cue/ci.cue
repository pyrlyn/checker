package ci

workflow: {
	name: "Repository standards audit"
	"on": {
		schedule: [{cron: "15 5 * * *"}]
		workflow_dispatch: {}
	}
	permissions: contents: "read"
	concurrency: {
		group: "pyrlyn-checker"
		"cancel-in-progress": false
	}
	jobs: audit: {
		"runs-on": "ubuntu-latest"
		"timeout-minutes": 20
		steps: [
			{uses: "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", with: {"persist-credentials": false}},
			{uses: "jdx/mise-action@409a78585f16b1cb5a75497118d8054c35839b01", with: {version: "2026.12.15"}},
			{name: "Install pinned Python tooling", run: "mise run setup"},
			{name: "Verify generated workflow and checker", run: "mise run ci:check && mise run typecheck && mise run test"},
			{
				name: "Audit configured organization (read only)"
				env: CHECKER_GITHUB_TOKEN: "${{ secrets.CHECKER_GITHUB_TOKEN }}"
				run: """
					set +e
					mise exec -- python -m pyrlyn_checker --public-report --format markdown > audit.md 2> audit.stderr
					status=$?
					if [ ! -s audit.md ]; then
					  echo "Audit failed before producing a redacted report; run privately to diagnose." > audit.md
					fi
					cat audit.md
					cat audit.md >> "$GITHUB_STEP_SUMMARY"
					exit "$status"
					"""
			},
		]
	}
}
