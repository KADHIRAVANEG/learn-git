# Release verification, 18 December 2026

The main merge dd16b57 passed GitHub CI in run 49487084807. Develop passed in run 49487084918. Deployment run 49487359609 failed in the SSH action with `Error: missing server host`. Live EC2 deployment therefore remains unverified. Configure the repository EC2_HOST secret, verify the SSH user and key, and rerun deployment before claiming the release is live.

The custom builder is developed on Develop. Its migration adds reusable questions and nullable exam snapshot columns. Existing exams continue using the original bank. New custom exams store their question and template snapshots. Existing attempts and records are preserved.

The custom builder browser walkthrough verified question creation, selection, scheduling, editing, immutable instructions in an existing exam, student terminal access, mobile overflow and a 10/10 result from the template criteria. Explicit field labels fix instruction editing after the schedule form resets. Exam startup now waits for template initialization before reporting readiness.
