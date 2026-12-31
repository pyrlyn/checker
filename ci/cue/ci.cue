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
			#checkout,
			#mise,
			#setup,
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
