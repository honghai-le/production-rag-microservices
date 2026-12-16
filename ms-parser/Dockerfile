# syntax=docker/dockerfile:1
# Lambda container image: Python 3.13 plus LibreOffice for legacy .doc files.
FROM public.ecr.aws/lambda/python:3.13

# LibreOffice: Amazon Linux 2023 has no package for it, so install the official RPMs.
# TODO: pin and check the version, the download URL and the system libraries it needs.
ARG LIBREOFFICE_VERSION=24.8.4
RUN dnf install -y tar gzip findutils cairo cups-libs libSM libXinerama nss dbus-libs \
 && curl -fsSL "https://download.documentfoundation.org/libreoffice/stable/${LIBREOFFICE_VERSION}/rpm/x86_64/LibreOffice_${LIBREOFFICE_VERSION}_Linux_x86-64_rpm.tar.gz" \
    | tar -xz -C /tmp \
 && dnf install -y /tmp/LibreOffice_*/RPMS/*.rpm \
 && ln -s /opt/libreoffice*/ /opt/libreoffice \
 && dnf clean all && rm -rf /tmp/LibreOffice_*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY handler.py ${LAMBDA_TASK_ROOT}/
COPY src/ ${LAMBDA_TASK_ROOT}/src/

# LibreOffice needs a writable HOME; in Lambda only /tmp is writable.
ENV HOME=/tmp

CMD ["handler.handler"]
