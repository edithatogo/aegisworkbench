FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:63ec2069b22b836288c00fca89029c41e14d08590f022fe3386d091c25d79c98
COPY modules/aegisarchive $SRC/aegisarchive
WORKDIR $SRC/aegisarchive
RUN bash .clusterfuzzlite/install.sh
ENV PATH="/src/aegisarchive/.venv/bin:${PATH}"
COPY .clusterfuzzlite/build.sh $SRC/
