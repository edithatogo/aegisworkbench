FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:df8f31d2589f479fbbdebd68b4fac05a05d38c7f23fa5905d88a5f0267ca5592
COPY modules/aegisarchive $SRC/aegisarchive
WORKDIR $SRC/aegisarchive
RUN bash .clusterfuzzlite/install.sh
ENV PATH="/src/aegisarchive/.venv/bin:${PATH}"
COPY .clusterfuzzlite/build.sh $SRC/
