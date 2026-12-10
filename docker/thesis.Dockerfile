# The TeX Live that builds the thesis (scripts/build_thesis.sh, make thesis).
# No build context: the script pipes this file to `docker build -`.

FROM texlive/texlive:latest-medium

# The medium image lacks packages the thesis uses (multirow, pgfgantt,
# adjustbox...). Until 10 Dec 2026 they were installed into a throwaway
# container on every build, a minute or two of download each time; baked
# in here once, a build is only latexmk.
RUN tlmgr install collection-latexextra
