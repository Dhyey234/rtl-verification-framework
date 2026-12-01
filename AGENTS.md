# RTL Verification and Mutation Testing Framework contributor instructions

- Keep this project standalone. Use project-local RTL, verification code, and public tool documentation.
- Run from Ubuntu WSL. Limit simulation compilation to two parallel workers and keep experiments reproducible.
- Keep baseline RTL and controlled mutation definitions separate. A simulator or build error is an infrastructure error.
- Run the regression and refresh checked-in evidence when changing the published experiment.
- Make incremental local Git commits. Publish only on explicit request.
