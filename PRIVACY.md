# Privacy

Cloud DevOps Agents (both the full edition and the directory edition) collects **no personal data** and sends
**nothing** to the author or to any third party.

- **No telemetry, analytics or tracking.** There is no server operated by this project.
- **Local files only.** Run records, lessons and logs are written to `.devops/` inside your own project and stay
  on your machine.
- **Your tools, your credentials.** The plugin has no code that reads, stores or sends credentials. When a task
  needs it, the agents run your own command-line tools (for example the AWS, Azure or Google Cloud CLIs, `kubectl`,
  `git`), and those tools use the credentials you have already configured, exactly as when you run them yourself.
  Your Claude Code permission settings decide which commands run. Use a read-only cloud role for daily work.
- **Directory edition.** It is instructions only and enforces nothing; see its README, "Safety in this edition".
- **Claude.** Your prompts and the files Claude reads are handled by Anthropic under your Claude plan and Anthropic's
  own privacy policy, as with any Claude Code session.

Questions: [open an issue](https://github.com/nasir-mahmood/cloud-devops-agents/issues).
