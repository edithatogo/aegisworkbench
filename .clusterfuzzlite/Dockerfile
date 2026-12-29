FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:41fc29dfffff39ad900d784f24371df5cce64ccf4c6711f671be3a28bb46ec08
COPY modules/aegisarchive $SRC/aegisarchive
WORKDIR $SRC/aegisarchive
RUN bash .clusterfuzzlite/install.sh
ENV PATH="/src/aegisarchive/.venv/bin:${PATH}"
COPY .clusterfuzzlite/build.sh $SRC/
