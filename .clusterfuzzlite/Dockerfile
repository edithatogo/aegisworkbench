FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:4b1ece46fb65c8cf16b8bcb5231bdc7b07f81f842efe9cc3fa9f451501b8e5d6
COPY modules/aegisarchive $SRC/aegisarchive
WORKDIR $SRC/aegisarchive
RUN bash .clusterfuzzlite/install.sh
ENV PATH="/src/aegisarchive/.venv/bin:${PATH}"
COPY .clusterfuzzlite/build.sh $SRC/
