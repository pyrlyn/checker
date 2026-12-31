package ci

// Runs on pull requests and on main. It must never use a repository secret: the audit
// credential belongs to the scheduled audit in ci.cue only.
checks: {
	name: "Checks"
	"on": {
		pull_request: {}
		push: branches: ["main"]
	}
	permissions: contents: "read"
	concurrency: {
		group:                "checks-${{ github.event.pull_request.number || github.sha }}"
		"cancel-in-progress": true
	}
	jobs: checks: {
		"runs-on":         "ubuntu-latest"
		"timeout-minutes": 10
		steps: [
			#checkout,
			#mise,
			#setup,
			{name: "Verify generated workflows", run: "mise run ci:check"},
			{name: "Type check", run: "mise run typecheck"},
			{name: "Test", run: "mise run test"},
		]
	}
}
