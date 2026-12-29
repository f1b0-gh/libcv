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
              node = pkgs.nodejs_24;
            in
            {
              inherit pkgs node;
              modules = pkgs.importNpmLock.buildNodeModules {
                npmRoot = ./.;
                nodejs = node;
                derivationArgs.npmInstallFlags = [ "--omit=optional" ];
              };
              fonts = pkgs.makeFontsConf { fontDirectories = [ pkgs.liberation_ttf ]; };
              tex = pkgs.texlive.withPackages (
                ps: with ps; [
                  scheme-basic
                  babel-french
                  enumitem
                  helvetic
                  hyphen-french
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
          node,
          modules,
        }:
        {
          default = self.packages.${system}.libcv;
          demo = pkgs.runCommand "libcv-astrok-demo" {
            nativeBuildInputs = [ self.packages.${system}.libcv node ];
          } ''
            ln -s ${modules}/node_modules node_modules
            mkdir -p "$out"
            libcv ${./examples/okf} --reader astrok --strict --layout modern -o "$out/index.html"
            libcv ${./examples/okf} --reader astrok --strict --layout modern -o "$out/cv.pdf"
            substituteInPlace "$out/index.html" \
              --replace-fail '<header>' '<header><a class="download" href="cv.pdf" download>Download PDF</a>' \
              --replace-fail '</style>' '
                .download {
                  float: right;
                  padding: .5em .8em;
                  border: 1px solid #c9cdd2;
                  border-radius: .35em;
                  color: var(--primary);
                  font-size: .85rem;
                  font-weight: 600;
                  text-decoration: none;
                }
                .download:hover, .download:focus-visible { background: var(--accent); }
                @media (max-width: 24em) { h1 { clear: right; } }
                @media print { .download { display: none; } }
              </style>'
          '';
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
          modules,
        }:
        let
          inherit (self.packages.${system}) libcv;
        in
        {
          inherit (self.packages.${system}) demo;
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
          ...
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
