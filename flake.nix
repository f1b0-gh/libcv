{
  description = "Render Markdown and OKF CVs as LaTeX, HTML or PDF";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs }:
    let
      inherit (nixpkgs) lib;
      project = (builtins.fromTOML (builtins.readFile ./pyproject.toml)).project;
      tools =
        lib.genAttrs
          [
            "x86_64-linux"
            "aarch64-linux"
            "x86_64-darwin"
            "aarch64-darwin"
          ]
          (
            system:
            let
              pkgs = nixpkgs.legacyPackages.${system};
            in
            {
              inherit pkgs;
              node = pkgs.nodejs_24;
              fonts = pkgs.makeFontsConf { fontDirectories = [ pkgs.liberation_ttf ]; };
              tex = pkgs.texlive.withPackages (
                ps: with ps; [
                  scheme-basic
                  enumitem
                  helvetic
                  lastpage
                  mdframed
                  needspace
                  xcolor
                  zref
                ]
              );
            }
          );
    in
    {
      packages = lib.mapAttrs (
        system:
        {
          pkgs,
          tex,
          fonts,
          ...
        }:
        {
          default = self.packages.${system}.libcv;
          libcv = pkgs.python3Packages.buildPythonPackage {
            pname = project.name;
            inherit (project) version;
            pyproject = true;
            src = lib.fileset.toSource {
              root = ./.;
              fileset = lib.fileset.unions [
                ./pyproject.toml
                ./README.md
                ./LICENSE
                ./src
              ];
            };

            # Use uv's bundled backend within the range declared in pyproject.toml.
            nativeBuildInputs = [ pkgs.uv ];
            buildPhase = ''
              runHook preBuild
              uv build --offline --no-cache --wheel --python ${pkgs.python3.interpreter}
              runHook postBuild
            '';
            dependencies = with pkgs.python3Packages; [
              markdown-it-py
              pyyaml
              weasyprint
            ];
            makeWrapperArgs = [
              "--prefix PATH : ${lib.makeBinPath [ tex ]}"
              "--set-default FONTCONFIG_FILE ${fonts}"
            ];
            pythonImportsCheck = [ "libcv" ];
            meta = {
              license = lib.licenses.asl20;
              mainProgram = "libcv";
            };
          };
        }
      ) tools;

      checks = lib.mapAttrs (
        system:
        {
          pkgs,
          tex,
          fonts,
          node,
        }:
        let
          inherit (self.packages.${system}) libcv;
          modules = pkgs.importNpmLock.buildNodeModules {
            npmRoot = ./.;
            nodejs = node;
            derivationArgs.npmInstallFlags = [ "--omit=optional" ];
          };
        in
        {
          tests =
            pkgs.runCommand "libcv-tests"
              {
                nativeBuildInputs = [
                  (pkgs.python3.withPackages (ps: [
                    libcv
                    ps.pytest
                  ]))
                  node
                  tex
                  pkgs.poppler-utils
                ];
                FONTCONFIG_FILE = fonts;
              }
              ''
                cp -R ${./tests} tests
                cp -R ${./examples} examples
                ln -s ${modules}/node_modules node_modules
                python -m pytest -p no:cacheprovider tests
                # Exercise the installed CLI without the test environment's TeX or fonts.
                env -u FONTCONFIG_FILE PATH="" ${lib.getExe libcv} examples/okf -o cv.pdf
                pdftotext cv.pdf - | grep -F 'Transit Atlas'
                touch "$out"
              '';
        }
      ) tools;

      devShells = lib.mapAttrs (
        _:
        {
          pkgs,
          tex,
          fonts,
          node,
        }:
        let
          libraryPath = if pkgs.stdenv.isDarwin then "DYLD_FALLBACK_LIBRARY_PATH" else "LD_LIBRARY_PATH";
        in
        {
          default = pkgs.mkShellNoCC {
            packages = [
              pkgs.python3
              pkgs.uv
              node
              tex
              pkgs.poppler-utils
            ];
            UV_PYTHON = pkgs.python3.interpreter;
            FONTCONFIG_FILE = fonts;
            # The PyPI WeasyPrint wheel loads these libraries through CFFI.
            ${libraryPath} = lib.makeLibraryPath (
              with pkgs;
              [
                fontconfig
                glib
                harfbuzz
                pango
              ]
            );
          };
        }
      ) tools;
    };
}
