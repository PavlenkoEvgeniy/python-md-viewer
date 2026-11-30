Name:           markdown-viewer
Version:        @VERSION@
Release:        1
Summary:        Read-only Markdown viewer with a file tree and outline
License:        MIT
URL:            https://github.com/PavlenkoEvgeniy/python-md-viewer
BuildArch:      %{_arch}

# The PyInstaller one-file payload follows the ELF image; stripping it could
# damage the archive, so skip the post-install strip and byte-compile steps.
%global __os_install_post %{nil}

%description
Markdown Viewer is a read-only Markdown reader with a file tree, outline,
search, RU/EN interface and a self-contained PyInstaller build.

%install
install -Dm755 %{_sourcedir}/MarkdownViewer %{buildroot}%{_bindir}/markdown-viewer
install -Dm644 %{_sourcedir}/markdown-viewer.desktop %{buildroot}%{_datadir}/applications/markdown-viewer.desktop
install -Dm644 %{_sourcedir}/markdown-viewer.png %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/markdown-viewer.png

%files
%{_bindir}/markdown-viewer
%{_datadir}/applications/markdown-viewer.desktop
%{_datadir}/icons/hicolor/256x256/apps/markdown-viewer.png
