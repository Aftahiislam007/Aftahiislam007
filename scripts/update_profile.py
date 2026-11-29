"""Refresh the marked GitHub activity section using the authenticated GitHub CLI."""

from collections import Counter
from datetime import date
import json
from pathlib import Path
import subprocess

from profile_charts import render_charts

LOGIN = "Aftahiislam007"
README = Path(__file__).resolve().parents[1] / "README.md"
START = "<!-- activity:start -->"
END = "<!-- activity:end -->"

PROFILE = """
query($login: String!) {
  user(login: $login) {
    id
    contributionsCollection {
      startedAt endedAt restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
      commitContributionsByRepository(maxRepositories: 100) {
        repository { isPrivate } contributions { totalCount }
      }
      pullRequestContributionsByRepository(maxRepositories: 100) {
        repository { isPrivate } contributions { totalCount }
      }
      pullRequestReviewContributionsByRepository(maxRepositories: 100) {
        repository { isPrivate } contributions { totalCount }
      }
      issueContributionsByRepository(maxRepositories: 100) {
        repository { isPrivate } contributions { totalCount }
      }
      repositoryContributions(first: 100) { nodes { repository { isPrivate } } }
    }
  }
}
"""

REPOSITORIES = """
query($login: String!, $id: ID!, $endCursor: String) {
  user(login: $login) {
    repositories(first: 25, after: $endCursor, ownerAffiliations: OWNER,
                 privacy: PUBLIC, orderBy: {field: NAME, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name url isFork isArchived stargazerCount forkCount
        languages(first: 100, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
        defaultBranchRef {
          target {
            ... on Commit {
              history(first: 1, author: {id: $id}) {
                totalCount nodes { committedDate }
              }
            }
          }
        }
      }
    }
  }
}
"""


def query_user(query, **variables):
    payload = {"query": query, "variables": {"login": LOGIN, **variables}}
    response = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=json.dumps(payload), text=True,
        stdout=subprocess.PIPE, check=True,
    )
    return json.loads(response.stdout)["data"]["user"]


def projects_for(user_id):
    projects = []
    cursor = None
    while True:
        page = query_user(REPOSITORIES, id=user_id, endCursor=cursor)["repositories"]
        projects.extend(repo for repo in page["nodes"] if repo["name"].lower() != LOGIN.lower())
        if not page["pageInfo"]["hasNextPage"]:
            return projects
        cursor = page["pageInfo"]["endCursor"]


def history(repo):
    branch = repo["defaultBranchRef"]
    return branch["target"]["history"] if branch else {"totalCount": 0, "nodes": []}


def latest_commit(repo):
    nodes = history(repo)["nodes"]
    return nodes[0]["committedDate"] if nodes else ""


def github_link(label, url, logo="github"):
    return f'[<img src="assets/logos/{logo}.svg" width="14" height="14" alt=""> {label}]({url})'


def project_table(projects):
    rows = [
        "| Repository | My commits | Latest of mine | Stars | Forks |",
        "| --- | ---: | --- | ---: | ---: |",
    ]
    for repo in projects:
        url = repo["url"]
        name = github_link(repo["name"], url)
        if repo["isFork"]:
            name += " (fork)"
        if repo["isArchived"]:
            name += " (archived)"
        commits = history(repo)["totalCount"]
        count = github_link(f"{commits:,}", f"{url}/commits/?author={LOGIN}") if commits else "0"
        latest = latest_commit(repo)[:10] or "—"
        rows.append(f"| {name} | {count} | {latest} | {repo['stargazerCount']:,} | {repo['forkCount']:,} |")
    return "\n".join(rows)


def language_mix(projects):
    sizes = Counter()
    for repo in projects:
        if repo["isFork"] or repo["languages"] is None:
            continue
        for edge in repo["languages"]["edges"] or []:
            if edge is not None:
                sizes[edge["node"]["name"]] += edge["size"]
    total = sum(sizes.values())
    return " · ".join(
        f"{language} {size / total:.0%}" for language, size in sizes.most_common(4)
    ) if total else ""


def count(by_repository, private=False):
    return sum(item["contributions"]["totalCount"]
               for item in by_repository if item["repository"]["isPrivate"] == private)


def activity(stats, projects):
    start = date.fromisoformat(stats["startedAt"][:10])
    end = date.fromisoformat(stats["endedAt"][:10])
    total = stats["contributionCalendar"]["totalContributions"]
    breakdowns = [stats[f"{kind}ContributionsByRepository"]
                  for kind in ("commit", "pullRequest", "pullRequestReview", "issue")]
    commits, pulls, reviews, _ = (count(items) for items in breakdowns)
    private = (stats["restrictedContributionsCount"]
               + sum(count(items, private=True) for items in breakdowns)
               + sum(node["repository"]["isPrivate"] for node in stats["repositoryContributions"]["nodes"]))
    blocks = [
        f"**{total:,} contributions** on my GitHub calendar · {start:%d %b %Y} – {end:%d %b %Y}",
        "![Monthly GitHub contributions for the last 12 calendar months](assets/charts/monthly.svg)",
        "| Public commits | Public pull requests | Public reviews | Private contributions |\n"
        "| ---: | ---: | ---: | ---: |\n"
        f"| {commits:,} | {pulls:,} | {reviews:,} | {private:,} |",
    ]
    languages = language_mix(projects)
    if languages:
        blocks.append(f"**Top languages by code size** across my public, non-fork projects · {languages}")

    blocks.extend([
        "### Project contributions",
        "![Public projects with the most commits attributed to me on their default branches](assets/charts/projects.svg)",
        "Commit counts cover my GitHub-attributed commits on each default branch over its full history. "
        "Stars and forks are repository totals.",
    ])
    recent = sorted((repo for repo in projects if latest_commit(repo)), key=latest_commit, reverse=True)
    if recent:
        blocks.extend(["**Most recent contributions**", project_table(recent[:3])])
    if projects:
        blocks.extend([
            f"<details>\n<summary>Browse all {len(projects)} public project repositories</summary>",
            project_table(sorted(projects, key=lambda repo: repo["name"].casefold())),
            "</details>",
        ])
    blocks.append(" · ".join([
        github_link("All repositories", f"https://github.com/{LOGIN}?tab=repositories"),
        github_link("Refresh history", f"https://github.com/{LOGIN}/{LOGIN}/actions/workflows/profile.yml", "githubactions"),
    ]))
    return "\n\n".join(blocks)


def main():
    original = README.read_text()
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) >= original.index(END):
        raise ValueError("Expected one ordered pair of activity markers in README.md")
    before = original.split(START)[0]
    after = original.split(END)[1]
    user = query_user(PROFILE)
    stats = user["contributionsCollection"]
    projects = projects_for(user["id"])
    section = activity(stats, projects)
    render_charts(
        stats, {repo["name"]: history(repo)["totalCount"] for repo in projects},
        README.parent / "assets/charts",
    )
    updated = f"{before}{START}\n\n{section}\n\n{END}{after}"
    if updated != original:
        README.write_text(updated)


if __name__ == "__main__":
    main()
