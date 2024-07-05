# Contributing

## General Guidelines
1. Keep PRs small and focused

Small and focused PRs are easiest to review and therefore fastest to merge.

Before and during writing your code think about what would make sense for
someone else to review. Think about your branch name and PR title, if they
have multiple changes in them, you should consider splitting your PR. Similarly,
if you're having trouble writing your PR description then you may have too many
changes for one PR.

2. Find errors in your code and dbt model definitions early (before merging!)

Follow the testing guidelines in `README.md` to ensure that your code won't break
when merged.

3. Do only _final_ checks in staging Airflow

The staging environment should be where we do our final checks before promoting to production.
Features should not sit in staging for an extended period of time.

For example:

- Is the job configured correctly?
- Are the environment variables set appropriately?
- Is the execution order correct?
- Can the database be accessed?

If issues are found that cannot be resolved quickly, fixing the work in a new feature 
branch should be your top priority. Be sure to notify the team of the issue, so they
know not to deploy to production until the issue is fixed. Also, give some thought about
how you could better test next time.

4. Promote to production

After merging your branch and doing final checks in staging Airflow you still need to manually
approve your work for it to be deployed to production. This is your responsibility as the author.
Be sure to go to the CI/CD pipeline and approve your build.

5. Keep the repo clean

Our git repositories are fantastic tools, but we need to take care of them. There are several 
ways we can help ourselves by keeping our repos clean:

- Delete branches (on GitHub and locally) after they are merged
  - This helps us quickly find active work
- Name your branches systematically with the format `<initials>/<description-of-the-change-being-made>`
  (example, `pl/ingest-data-from-fancy-new-geolocation-api`)
	- The initials make it easy to know who is the primary author of work and quickly find 
      branches owned by someone specific
  - The description again helps to find the right branch
  - If the branch no longer appropriate describes the changes, rename the branch, or maybe you
    have too many changes in your branch. In this case consider creating a new branch and 
    cherry-picking commits.
- Provide helpful names and thorough descriptions for your PRs
  - This helps tremendously with reviews
  - Descriptions should include context for the change, explanations of design decisions, 
    relevant Asana tasks, links to documentation, how the work was tested, screenshots, etc.
- Provide thoughtful commit messages
  - These can be helpful to understand the context around why a change is made
    (see https://chris.beams.io/posts/git-commit/)
- Keep a clean git commit history
  - Use `git rebase --interactive` to re-order and/or combine ("squash"/"fixup") commits.
    You can also take this opportunity to reword commit messages.
  - Be sure not to re-write git history after people have started reviewing. This makes it 
    hard to know where people left off and where to continue.

## Git Workflow

The `deng-jobs` repo uses a single-branch git workflow.

1. Create your feature branch, make your code changes, push your commits to GitHub
2. Test your job locally and in the development Airflow, and ensure it succeeds 
   and works as expected
3. Open a PR into `main`, chose a descriptive title, write a helpful description (including how your 
   code changes were tested), and request reviews
4. Once approved, merge your PR, and delete your feature branch in GitHub
5. Check that the CI/CD pipeline successfully deployed your code to the staging Airflow
6. Verify that the jobs you modified run successfully in staging
7. Go to the CI/CD pipeline and press the "Approve" button to trigger the pipeline to deploy
   to production
8. Check that the CI/CD pipeline successfully deployed your code to the production Airflow
9. Monitor the production Airflow to ensure jobs are not failing following the merge
