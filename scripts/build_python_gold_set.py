"""Build a 100-example Python gold set as a file the Tuning app's Import accepts.

Usage:
    uv run python scripts/build_python_gold_set.py
    uv run python scripts/build_python_gold_set.py --out gold-data/python.json

The examples come from three kinds of source:

- **real**: one module or one small package from a permissively licensed
  open-source project, downloaded from GitHub at a pinned commit;
- **perturbed**: modules from heavily used projects with their public names,
  parameters and some defaults changed, so a model that writes from memory
  rather than from the source loses faithfulness points;
- **synthetic**: small inputs in `scripts/gold_sources/python/synthetic/`,
  each aimed at one feature of the Python adapter.

Every input goes through the Docs app's own intake (`prepare_input`), so it is
stored exactly as an upload would be, and its expected page is seeded from the
`parser` strategy. All examples are imported as drafts: the structure is
exact, but the prose still needs a human review before approval.

Splits are assigned per project, so no project spans train, dev and test.
Downloads are cached in `.plain/gold-sources/`; nothing is extracted to disk.
"""

import argparse
import io
import logging
import re
import sys
import tarfile
import tokenize
import urllib.request
import warnings
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from d2u.generation.runner import generate_for_bundle
from d2u.generation.strategies import GenerationConfig
from d2u.schemas.gold import GoldExampleFile, GoldInput, GoldSetFile, GoldSplit
from d2u.sources.archive import ArchiveLimits
from d2u.sources.exceptions import SourcesError
from d2u.sources.intake import RawInput, prepare_input
from d2u.sources.registry import enabled_adapters

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent
SYNTHETIC_DIR = (
    Path(__file__).resolve().parent / "gold_sources" / "python" / "synthetic"
)
DEFAULT_OUT = REPO_ROOT / "gold-data" / "python-gold-set.json"
DEFAULT_CACHE = REPO_ROOT / ".plain" / "gold-sources"
GOLD_SET_NAME = "Python gold v1"

# The same limits the apps enforce by default (SOURCES_ZIP_*, GENERATIONS_MAX_INPUT_BYTES,
# GOLDSETS_MAX_IMPORT_BYTES); an example the Docs app would refuse is useless as gold.
LIMITS = ArchiveLimits(
    max_uncompressed_bytes=52_428_800, max_file_bytes=5_242_880, max_entries=5000
)
MAX_INPUT_BYTES = 1_048_576
MAX_IMPORT_BYTES = 10_485_760
DOWNLOAD_TIMEOUT_S = 60


@dataclass(frozen=True, slots=True)
class Repo:
    """A GitHub project pinned to one commit, and the split all its examples use."""

    slug: str
    tag: str
    commit: str
    license: str
    split: GoldSplit


@dataclass(frozen=True, slots=True)
class Slice:
    """One example cut from a repo: the files to include, and any perturbation.

    `renames` maps identifiers to new names (see `perturb`); `replacements`
    replace exact text, every occurrence, after the renames.
    """

    id: str
    repo: str
    paths: tuple[str, ...]
    renames: dict[str, str] = field(default_factory=dict)
    replacements: tuple[tuple[str, str], ...] = ()

    @property
    def kind(self) -> str:
        """`perturbed` when the source is changed, otherwise `real`."""
        return "perturbed" if self.renames or self.replacements else "real"


REPOS: dict[str, Repo] = {
    repo.slug: repo
    for repo in (
        # train
        Repo(
            "mahmoud/boltons",
            "26.2.0",
            "4332b35a278d694f30c99881faa61cde695c7a96",
            "BSD-3-Clause",
            "train",
        ),
        Repo(
            "tkem/cachetools",
            "v8.0.5",
            "b8a9bd911937cfaa590fd9d5c768bcff72ccd4ae",
            "MIT",
            "train",
        ),
        Repo(
            "pytoolz/toolz",
            "1.2.0",
            "451af60dec590a6010e2babdbf391ea8f815122f",
            "BSD-3-Clause",
            "train",
        ),
        Repo(
            "more-itertools/more-itertools",
            "v11.2.1",
            "4aeb4338ae1407d8da9723e86da99efeb446f719",
            "MIT",
            "train",
        ),
        Repo(
            "grantjenks/python-sortedcontainers",
            "v2.4.0",
            "a1f52d6713dd2c2713a881d4f4d86ed68ff71cab",
            "Apache-2.0",
            "train",
        ),
        Repo(
            "hukkin/tomli",
            "2.5.0",
            "a2a578949199336ebc3884eeba4aede87da41ef2",
            "MIT",
            "train",
        ),
        Repo(
            "pallets/itsdangerous",
            "2.2.0",
            "096c8d42545d3b68ea21a4f890fb2b2d8979c0bd",
            "BSD-3-Clause",
            "train",
        ),
        Repo(
            "pallets/markupsafe",
            "3.0.4",
            "ece26078ec168ebac69f02877238e68d4b376c91",
            "BSD-3-Clause",
            "train",
        ),
        Repo(
            "python-attrs/attrs",
            "26.1.0",
            "7bfc49e9b22d5ba25b6e429524c3d49fee27cb36",
            "MIT",
            "train",
        ),
        Repo(
            "python-attrs/cattrs",
            "v26.2.1",
            "995d66ad358db7e4c9f9285e61cba65e73b960b8",
            "MIT",
            "train",
        ),
        Repo(
            "agronholm/anyio",
            "4.16.0",
            "0ddd02d6a44a68cfdf0210783c2a2a1b02334d9a",
            "MIT",
            "train",
        ),
        Repo(
            "tox-dev/platformdirs",
            "4.16.0",
            "47422a946bd8ac67c1bd3a63794dcbecf594b92a",
            "MIT",
            "train",
        ),
        Repo(
            "psf/requests",
            "v2.34.2",
            "6e83187b8feb273ed4c6cdab5efd8d54901dfab3",
            "Apache-2.0",
            "train",
        ),
        Repo(
            "pallets/click",
            "8.5.1",
            "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
            "BSD-3-Clause",
            "train",
        ),
        # dev
        Repo(
            "pypa/packaging",
            "26.4",
            "19a13d0652ab358ac6be3f069a7fb2f1b304ac73",
            "Apache-2.0 OR BSD-2-Clause",
            "dev",
        ),
        Repo(
            "jd/tenacity",
            "9.2.1",
            "4410996dd9a96864a2733ce0778bcaa112b72811",
            "Apache-2.0",
            "dev",
        ),
        Repo(
            "python-humanize/humanize",
            "4.17.0",
            "a95004512dde4e8f0269946bb4af754382347441",
            "MIT",
            "dev",
        ),
        Repo(
            "r1chardj0n3s/parse",
            "1.22.4",
            "175b52d5079dd632332bdc8a075f25867d5a6a17",
            "MIT",
            "dev",
        ),
        Repo(
            "docopt/docopt",
            "0.6.2",
            "944641a7357376a43151bd4a3ca44f9c07c4d1ae",
            "MIT",
            "dev",
        ),
        Repo(
            "pallets/jinja",
            "3.1.6",
            "15206881c006c79667fe5154fe80c01c65410679",
            "BSD-3-Clause",
            "dev",
        ),
        # test
        Repo(
            "networkx/networkx",
            "networkx-3.7",
            "49ca2290b80c1389eb4d8d8e49dcba73f8fec016",
            "BSD-3-Clause",
            "test",
        ),
        Repo(
            "hynek/structlog",
            "26.1.0",
            "8174a86a2f14b5bd295eded733ff5fffc12aa173",
            "MIT OR Apache-2.0",
            "test",
        ),
        Repo(
            "jmespath/jmespath.py",
            "1.1.0",
            "6ff419a8b171d055a9bfc6904605bceb8b7a80ef",
            "MIT",
            "test",
        ),
        Repo(
            "jpvanhal/inflection",
            "0.6.1",
            "1d1699df2a988bc3038326d1663ee2510df33a69",
            "MIT",
            "test",
        ),
        Repo(
            "dbader/schedule",
            "1.2.2",
            "82a43db1b938d8fdf60103bd41f329e06c8d3651",
            "MIT",
            "test",
        ),
        Repo(
            "pallets/werkzeug",
            "3.1.9",
            "6604c3b8784ecc7cf5ac0b7412d916989b4c7d45",
            "BSD-3-Clause",
            "test",
        ),
    )
}

SLICES: tuple[Slice, ...] = (
    # boltons: standalone utility modules
    Slice("boltons-iterutils", "mahmoud/boltons", ("boltons/iterutils.py",)),
    Slice("boltons-strutils", "mahmoud/boltons", ("boltons/strutils.py",)),
    Slice("boltons-cacheutils", "mahmoud/boltons", ("boltons/cacheutils.py",)),
    Slice("boltons-dictutils", "mahmoud/boltons", ("boltons/dictutils.py",)),
    Slice("boltons-setutils", "mahmoud/boltons", ("boltons/setutils.py",)),
    Slice("boltons-timeutils", "mahmoud/boltons", ("boltons/timeutils.py",)),
    Slice("boltons-fileutils", "mahmoud/boltons", ("boltons/fileutils.py",)),
    Slice("boltons-queueutils", "mahmoud/boltons", ("boltons/queueutils.py",)),
    Slice("boltons-mathutils", "mahmoud/boltons", ("boltons/mathutils.py",)),
    Slice("boltons-listutils", "mahmoud/boltons", ("boltons/listutils.py",)),
    # cachetools: a package with decorators and re-exports
    Slice(
        "cachetools-package",
        "tkem/cachetools",
        (
            "src/cachetools/__init__.py",
            "src/cachetools/_cached.py",
            "src/cachetools/_cachedmethod.py",
            "src/cachetools/_decorator.py",
            "src/cachetools/_descriptor.py",
            "src/cachetools/func.py",
            "src/cachetools/keys.py",
        ),
    ),
    # toolz: many small functions
    Slice("toolz-itertoolz", "pytoolz/toolz", ("toolz/itertoolz.py",)),
    Slice("toolz-dicttoolz", "pytoolz/toolz", ("toolz/dicttoolz.py",)),
    Slice("toolz-functoolz", "pytoolz/toolz", ("toolz/functoolz.py",)),
    Slice(
        "more-itertools-recipes",
        "more-itertools/more-itertools",
        ("more_itertools/recipes.py",),
    ),
    # sortedcontainers: Sphinx docstrings, many methods
    Slice(
        "sortedcontainers-sortedset",
        "grantjenks/python-sortedcontainers",
        ("sortedcontainers/sortedset.py",),
    ),
    Slice(
        "sortedcontainers-sorteddict",
        "grantjenks/python-sortedcontainers",
        ("sortedcontainers/sorteddict.py",),
    ),
    Slice(
        "sortedcontainers-sortedlist",
        "grantjenks/python-sortedcontainers",
        ("sortedcontainers/sortedlist.py",),
    ),
    # tomli: src layout, tiny public API over a private parser
    Slice(
        "tomli-package",
        "hukkin/tomli",
        (
            "src/tomli/__init__.py",
            "src/tomli/_parser.py",
            "src/tomli/_re.py",
            "src/tomli/_types.py",
        ),
    ),
    # itsdangerous
    Slice(
        "itsdangerous-package",
        "pallets/itsdangerous",
        (
            "src/itsdangerous/__init__.py",
            "src/itsdangerous/_json.py",
            "src/itsdangerous/encoding.py",
            "src/itsdangerous/exc.py",
            "src/itsdangerous/serializer.py",
            "src/itsdangerous/signer.py",
            "src/itsdangerous/timed.py",
            "src/itsdangerous/url_safe.py",
        ),
    ),
    Slice(
        "itsdangerous-signer", "pallets/itsdangerous", ("src/itsdangerous/signer.py",)
    ),
    Slice("itsdangerous-timed", "pallets/itsdangerous", ("src/itsdangerous/timed.py",)),
    Slice(
        "markupsafe-package",
        "pallets/markupsafe",
        ("src/markupsafe/__init__.py", "src/markupsafe/_native.py"),
    ),
    # attrs: decorators and factories
    Slice("attrs-validators", "python-attrs/attrs", ("src/attr/validators.py",)),
    Slice("attrs-converters", "python-attrs/attrs", ("src/attr/converters.py",)),
    Slice(
        "attrs-filters-setters",
        "python-attrs/attrs",
        ("src/attr/filters.py", "src/attr/setters.py"),
    ),
    # cattrs: generics and overloads
    Slice(
        "cattrs-preconf-json", "python-attrs/cattrs", ("src/cattrs/preconf/json.py",)
    ),
    Slice(
        "cattrs-strategies",
        "python-attrs/cattrs",
        (
            "src/cattrs/strategies/__init__.py",
            "src/cattrs/strategies/_class_methods.py",
            "src/cattrs/strategies/_subclasses.py",
            "src/cattrs/strategies/_unions.py",
        ),
    ),
    Slice("cattrs-cols", "python-attrs/cattrs", ("src/cattrs/cols.py",)),
    # anyio: async
    Slice("anyio-streams-memory", "agronholm/anyio", ("src/anyio/streams/memory.py",)),
    Slice(
        "anyio-streams-stapled", "agronholm/anyio", ("src/anyio/streams/stapled.py",)
    ),
    Slice("anyio-to-thread", "agronholm/anyio", ("src/anyio/to_thread.py",)),
    Slice("anyio-functools", "agronholm/anyio", ("src/anyio/functools.py",)),
    Slice("anyio-abc-streams", "agronholm/anyio", ("src/anyio/abc/_streams.py",)),
    # platformdirs: abstract base class and a subclass
    Slice("platformdirs-api", "tox-dev/platformdirs", ("src/platformdirs/api.py",)),
    Slice("platformdirs-unix", "tox-dev/platformdirs", ("src/platformdirs/unix.py",)),
    # packaging
    Slice("packaging-version", "pypa/packaging", ("src/packaging/version.py",)),
    Slice("packaging-specifiers", "pypa/packaging", ("src/packaging/specifiers.py",)),
    Slice("packaging-markers", "pypa/packaging", ("src/packaging/markers.py",)),
    Slice(
        "packaging-requirements", "pypa/packaging", ("src/packaging/requirements.py",)
    ),
    Slice("packaging-utils", "pypa/packaging", ("src/packaging/utils.py",)),
    Slice("packaging-tags", "pypa/packaging", ("src/packaging/tags.py",)),
    # tenacity: callable strategy classes
    Slice("tenacity-stop", "jd/tenacity", ("tenacity/stop.py",)),
    Slice("tenacity-wait", "jd/tenacity", ("tenacity/wait.py",)),
    Slice("tenacity-retry", "jd/tenacity", ("tenacity/retry.py",)),
    Slice(
        "tenacity-callbacks",
        "jd/tenacity",
        ("tenacity/after.py", "tenacity/before.py", "tenacity/before_sleep.py"),
    ),
    # humanize
    Slice("humanize-number", "python-humanize/humanize", ("src/humanize/number.py",)),
    Slice("humanize-time", "python-humanize/humanize", ("src/humanize/time.py",)),
    Slice(
        "humanize-filesize-lists",
        "python-humanize/humanize",
        ("src/humanize/filesize.py", "src/humanize/lists.py"),
    ),
    # single-module projects
    Slice("parse-module", "r1chardj0n3s/parse", ("parse/__init__.py",)),
    Slice("docopt-module", "docopt/docopt", ("docopt.py",)),
    Slice("inflection-module", "jpvanhal/inflection", ("inflection/__init__.py",)),
    Slice("schedule-module", "dbader/schedule", ("schedule/__init__.py",)),
    # networkx: NumPy-style docstrings
    Slice(
        "networkx-degree-centrality",
        "networkx/networkx",
        ("networkx/algorithms/centrality/degree_alg.py",),
    ),
    Slice(
        "networkx-closeness",
        "networkx/networkx",
        ("networkx/algorithms/centrality/closeness.py",),
    ),
    Slice(
        "networkx-approx-clique",
        "networkx/networkx",
        ("networkx/algorithms/approximation/clique.py",),
    ),
    Slice(
        "networkx-bipartite-basic",
        "networkx/networkx",
        ("networkx/algorithms/bipartite/basic.py",),
    ),
    Slice(
        "networkx-boundary", "networkx/networkx", ("networkx/algorithms/boundary.py",)
    ),
    Slice("networkx-bridges", "networkx/networkx", ("networkx/algorithms/bridges.py",)),
    # structlog: Google-style docstrings
    Slice("structlog-processors", "hynek/structlog", ("src/structlog/processors.py",)),
    Slice(
        "structlog-contextvars", "hynek/structlog", ("src/structlog/contextvars.py",)
    ),
    Slice("structlog-dev", "hynek/structlog", ("src/structlog/dev.py",)),
    Slice("structlog-stdlib", "hynek/structlog", ("src/structlog/stdlib.py",)),
    # jmespath: few type hints
    Slice("jmespath-functions", "jmespath/jmespath.py", ("jmespath/functions.py",)),
    Slice("jmespath-lexer", "jmespath/jmespath.py", ("jmespath/lexer.py",)),
    # Perturbed: widely known APIs with their names and some defaults changed.
    Slice(
        "requests-api-perturbed",
        "psf/requests",
        ("src/requests/api.py",),
        renames={
            "request": "send_request",
            "get": "fetch",
            "options": "probe",
            "head": "fetch_headers",
            "post": "submit",
            "put": "replace",
            "patch": "amend",
            "delete": "remove",
            "params": "query",
        },
    ),
    Slice(
        "requests-auth-perturbed",
        "psf/requests",
        ("src/requests/auth.py",),
        renames={
            "AuthBase": "CredentialsBase",
            "HTTPBasicAuth": "BasicCredentials",
            "HTTPProxyAuth": "ProxyCredentials",
            "HTTPDigestAuth": "DigestCredentials",
            "build_digest_header": "make_digest_header",
            "handle_401": "on_unauthorized",
            "handle_redirect": "on_redirect",
            "init_per_thread_state": "reset_thread_state",
        },
    ),
    Slice(
        "requests-structures-perturbed",
        "psf/requests",
        ("src/requests/structures.py",),
        renames={
            "CaseInsensitiveDict": "FoldedKeyDict",
            "LookupDict": "AttrLookup",
            "lower_items": "folded_items",
        },
    ),
    Slice(
        "click-utils-perturbed",
        "pallets/click",
        ("src/click/utils.py",),
        renames={
            "echo": "emit",
            "open_file": "open_stream",
            "format_filename": "display_filename",
            "get_app_dir": "app_config_dir",
            "make_str": "to_text",
            "shorten": "basename_only",
            "roaming": "use_roaming",
            "force_posix": "posix_style",
        },
    ),
    Slice(
        "click-formatting-perturbed",
        "pallets/click",
        ("src/click/formatting.py",),
        renames={
            "HelpFormatter": "UsageWriter",
            "wrap_text": "reflow_text",
            "measure_table": "column_widths",
            "iter_rows": "padded_rows",
            "join_options": "merge_option_names",
            "write_dl": "write_definitions",
            "write_usage": "emit_usage",
            "write_heading": "emit_heading",
            "preserve_paragraphs": "keep_paragraphs",
        },
        replacements=(("indent_increment: int = 2,", "indent_increment: int = 4,"),),
    ),
    Slice(
        "click-exceptions-perturbed",
        "pallets/click",
        ("src/click/exceptions.py",),
        renames={
            "ClickException": "CliError",
            "UsageError": "CliUsageError",
            "BadParameter": "InvalidParameter",
            "MissingParameter": "AbsentParameter",
            "NoSuchOption": "UnknownOption",
            "NoSuchCommand": "UnknownCommand",
            "BadOptionUsage": "InvalidOptionUsage",
            "BadArgumentUsage": "InvalidArgumentUsage",
            "FileError": "FileAccessError",
            "format_message": "render_message",
        },
    ),
    Slice(
        "click-termui-perturbed",
        "pallets/click",
        ("src/click/termui.py",),
        renames={
            "progressbar": "progress_tracker",
            "unstyle": "strip_ansi_style",
            "secho": "styled_echo",
            "getchar": "read_keypress",
            "echo_via_pager": "page_output",
            "hidden_prompt_func": "read_hidden_input",
            "raw_terminal": "raw_tty_mode",
            "get_pager_file": "pager_stream",
            "show_eta": "display_eta",
            "show_percent": "display_percent",
            "show_pos": "display_position",
            "bar_template": "bar_format",
        },
        replacements=(
            ("width: int = 36,", "width: int = 48,"),
            ('fill_char: str = "#",', 'fill_char: str = "=",'),
        ),
    ),
    Slice(
        "click-decorators-perturbed",
        "pallets/click",
        ("src/click/decorators.py",),
        renames={
            "pass_context": "inject_context",
            "pass_obj": "inject_obj",
            "make_pass_decorator": "make_injector",
            "pass_meta_key": "inject_meta_key",
            "confirmation_option": "confirm_flag",
            "password_option": "secret_option",
            "version_option": "show_version_option",
            "help_option": "usage_option",
        },
    ),
    Slice(
        "jinja-tests-perturbed",
        "pallets/jinja",
        ("src/jinja2/tests.py",),
        renames={
            "test_odd": "check_odd",
            "test_even": "check_even",
            "test_divisibleby": "check_multiple_of",
            "test_defined": "check_defined",
            "test_undefined": "check_missing",
            "test_mapping": "check_dict_like",
            "test_sequence": "check_list_like",
            "test_sameas": "check_identical",
            "test_escaped": "check_markup",
            "test_in": "check_member",
            "num": "divisor",
            "seq": "container",
        },
    ),
    Slice(
        "jinja-meta-perturbed",
        "pallets/jinja",
        ("src/jinja2/meta.py",),
        renames={
            "find_undeclared_variables": "collect_free_names",
            "find_referenced_templates": "collect_template_refs",
            "TrackingCodeGenerator": "NameTrackingGenerator",
            "enter_frame": "begin_frame",
        },
    ),
    Slice(
        "jinja-utils-perturbed",
        "pallets/jinja",
        ("src/jinja2/utils.py",),
        renames={
            "pass_context": "with_context",
            "pass_eval_context": "with_eval_context",
            "pass_environment": "with_environment",
            "select_autoescape": "autoescape_for",
            "generate_lorem_ipsum": "placeholder_text",
            "htmlsafe_json_dumps": "safe_json_for_html",
            "LRUCache": "RecentCache",
            "Cycler": "RoundRobin",
            "Joiner": "Separator",
            "urlize": "linkify_urls",
            "open_if_exists": "open_optional",
            "object_type_repr": "type_description",
            "import_string": "load_by_path",
            "trim_url_limit": "max_url_length",
            "enabled_extensions": "escape_extensions",
            "disabled_extensions": "plain_extensions",
            "default_for_string": "escape_strings",
        },
        replacements=(
            ("escape_strings: bool = True,", "escape_strings: bool = False,"),
        ),
    ),
    Slice(
        "werkzeug-security-perturbed",
        "pallets/werkzeug",
        ("src/werkzeug/security.py",),
        renames={
            "gen_salt": "random_salt",
            "generate_password_hash": "hash_password",
            "check_password_hash": "verify_password",
            "safe_join": "join_within",
            "pwhash": "stored_hash",
            "salt_length": "salt_size",
        },
        replacements=(("salt_size: int = 16", "salt_size: int = 24"),),
    ),
    Slice(
        "werkzeug-urls-perturbed",
        "pallets/werkzeug",
        ("src/werkzeug/urls.py",),
        renames={"uri_to_iri": "decode_uri", "iri_to_uri": "encode_iri"},
    ),
    Slice(
        "werkzeug-proxy-fix-perturbed",
        "pallets/werkzeug",
        ("src/werkzeug/middleware/proxy_fix.py",),
        renames={
            "ProxyFix": "ForwardedHeadersFix",
            "x_for": "trusted_for",
            "x_proto": "trusted_proto",
            "x_host": "trusted_host",
            "x_port": "trusted_port",
            "x_prefix": "trusted_prefix",
        },
    ),
    Slice(
        "werkzeug-etag-perturbed",
        "pallets/werkzeug",
        ("src/werkzeug/datastructures/etag.py",),
        renames={
            "ETags": "EntityTags",
            "as_set": "to_set",
            "is_weak": "has_weak",
            "is_strong": "has_strong",
            "contains_weak": "matches_weak",
            "contains_raw": "matches_raw",
            "to_header": "header_value",
        },
    ),
)

# Synthetic inputs are independent of each other; most train, a few held out.
SYNTHETIC_SPLITS: dict[str, GoldSplit] = {
    "s03_numpy_docstrings": "dev",
    "s12_generics": "dev",
    "s09_parameter_kinds": "test",
    "s17_nested_package": "test",
}


class BuildError(Exception):
    """A source could not be fetched, or an example could not be built."""


def tarball_url(repo: Repo) -> str:
    """The GitHub tarball for a repo's pinned commit."""
    return f"https://codeload.github.com/{repo.slug}/tar.gz/{repo.commit}"


def fetch_tarball(repo: Repo, cache_dir: Path) -> bytes:
    """The repo's tarball, downloaded once and then read from the cache."""
    cached = cache_dir / f"{repo.slug.replace('/', '__')}-{repo.commit}.tar.gz"
    if cached.exists():
        return cached.read_bytes()
    logger.info("Downloading %s at %s", repo.slug, repo.tag)
    with urllib.request.urlopen(
        tarball_url(repo), timeout=DOWNLOAD_TIMEOUT_S
    ) as response:
        data = response.read()
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(data)
    return data


def read_tar_files(data: bytes, paths: tuple[str, ...]) -> dict[str, str]:
    """Read the named files from a GitHub tarball in memory.

    GitHub puts everything under one top-level folder; `paths` are relative
    to it.

    Raises:
        BuildError: A path is missing, or is not a regular UTF-8 file.
    """
    wanted = set(paths)
    found: dict[str, str] = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive.getmembers():
            relative = member.name.split("/", 1)[-1]
            if relative not in wanted:
                continue
            handle = archive.extractfile(member) if member.isfile() else None
            if handle is None:
                raise BuildError(f"{relative} is not a regular file")
            found[relative] = handle.read().decode("utf-8")
    missing = wanted - found.keys()
    if missing:
        raise BuildError(f"missing from the tarball: {', '.join(sorted(missing))}")
    return {path: found[path] for path in paths}


def perturb(
    text: str, *, renames: dict[str, str], replacements: tuple[tuple[str, str], ...]
) -> str:
    """Rename identifiers, then apply exact replacements.

    Names are renamed wherever they are code. Inside strings and comments
    they are renamed only where they read as code, so prose such as "Sends
    a GET request" survives a `request` rename.

    Raises:
        BuildError: A replacement's text doesn't occur, so the perturbation
            would silently do nothing.
    """
    if renames:
        text = _rename_identifiers(text, renames)
    for old, new in replacements:
        if old not in text:
            raise BuildError(f"replacement text not found: {old!r}")
        text = text.replace(old, new)
    return text


_STRING_TOKENS = {tokenize.STRING, tokenize.FSTRING_MIDDLE}


def _rename_identifiers(text: str, renames: dict[str, str]) -> str:
    names = "|".join(re.escape(name) for name in renames)
    any_name = re.compile(rf"\b({names})\b")
    # Where a name in a docstring reads as code: `x`, ``x``, :func:`x`, obj.x,
    # @x, .. autoclass:: x, :param x:, :type x:, x(...), x=...
    code_like = re.compile(
        rf"(?:(?<=[`.@])|(?<=:: )|(?<=:param )|(?<=:type ))\b({names})\b"
        rf"|\b({names})\b(?=[(`=])"
    )
    import_line = re.compile(r"^\s*(?:>>> )?(?:from \S+ )?import .*$", re.MULTILINE)

    def rename(match: re.Match[str]) -> str:
        return renames[match.group(1) or match.group(2)]

    def rename_in_string(string: str) -> str:
        string = import_line.sub(
            lambda line: any_name.sub(rename, line.group(0)), string
        )
        return code_like.sub(rename, string)

    line_starts = [0]
    for line in text.splitlines(keepends=True):
        line_starts.append(line_starts[-1] + len(line))

    def offset(position: tuple[int, int]) -> int:
        return line_starts[position[0] - 1] + position[1]

    pieces: list[str] = []
    copied_to = 0
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.NAME and token.string in renames:
            replacement = renames[token.string]
        elif token.type == tokenize.COMMENT:
            replacement = any_name.sub(rename, token.string)
        elif token.type in _STRING_TOKENS:
            replacement = rename_in_string(token.string)
        else:
            continue
        start, end = offset(token.start), offset(token.end)
        pieces.append(text[copied_to:start])
        pieces.append(replacement)
        copied_to = end
    pieces.append(text[copied_to:])
    return "".join(pieces)


def raw_input_for(files: dict[str, str]) -> RawInput:
    """The upload a person would make: one file as itself, several as a zip."""
    if len(files) == 1:
        [(path, text)] = files.items()
        return RawInput(
            origin="file",
            data=text.encode("utf-8"),
            filename=PurePosixPath(path).name,
            language="python",
        )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, text in files.items():
            archive.writestr(path, text)
    return RawInput(
        origin="zip", data=buffer.getvalue(), filename="input.zip", language="python"
    )


def build_example(
    *, files: dict[str, str], split: GoldSplit, notes: str
) -> GoldExampleFile:
    """Run files through the Docs app's intake and seed the page from the parser.

    Raises:
        BuildError: The input is over the upload cap.
        InputError: The input doesn't parse, or has no public operations.
    """
    raw = raw_input_for(files)
    if len(raw.data) > MAX_INPUT_BYTES:
        raise BuildError(
            f"input is {len(raw.data)} bytes, over the {MAX_INPUT_BYTES}-byte cap"
        )
    prepared = prepare_input(raw, adapters=enabled_adapters(["python"]), limits=LIMITS)
    page = generate_for_bundle(
        strategy="parser",
        bundle=prepared.bundle,
        adapter=prepared.adapter,
        config=GenerationConfig(),
    ).page
    gold_input = GoldInput(
        origin=raw.origin,
        files={file.path: file.text for file in prepared.bundle.files},
        entry=prepared.bundle.entry,
    )
    return GoldExampleFile(
        input=gold_input, expected=page, split=split, status="draft", notes=notes
    )


def slice_notes(item: Slice, repo: Repo) -> str:
    """Provenance for an example cut from a repo, shown to reviewers."""
    lines = [
        f"{item.id} ({item.kind})",
        f"Source: https://github.com/{repo.slug}/tree/{repo.commit} (tag {repo.tag}, {repo.license})",
        f"Files: {', '.join(item.paths)}",
    ]
    if item.renames:
        lines.append(
            "Renamed: "
            + ", ".join(f"{old} -> {new}" for old, new in item.renames.items())
        )
    if item.replacements:
        lines.append(
            "Changed: " + "; ".join(f"{old} -> {new}" for old, new in item.replacements)
        )
    lines.append(
        "Expected page seeded from the parser; review the prose before approving."
    )
    return "\n".join(lines)


def slice_examples(cache_dir: Path) -> list[GoldExampleFile]:
    """One example per slice, in `SLICES` order."""
    examples: list[GoldExampleFile] = []
    for item in SLICES:
        repo = REPOS[item.repo]
        files = read_tar_files(fetch_tarball(repo, cache_dir), item.paths)
        files = {
            path: perturb(text, renames=item.renames, replacements=item.replacements)
            for path, text in files.items()
        }
        examples.append(
            build_example(files=files, split=repo.split, notes=slice_notes(item, repo))
        )
        report(item.id, examples[-1])
    return examples


def synthetic_examples() -> list[GoldExampleFile]:
    """One example per folder in `SYNTHETIC_DIR`, its files at their paths in the folder."""
    examples: list[GoldExampleFile] = []
    for folder in sorted(path for path in SYNTHETIC_DIR.iterdir() if path.is_dir()):
        files = {
            file.relative_to(folder).as_posix(): file.read_text(encoding="utf-8")
            for file in sorted(folder.rglob("*"))
            if file.is_file()
        }
        notes = (
            f"{folder.name} (synthetic)\n"
            f"Source: scripts/gold_sources/python/synthetic/{folder.name}\n"
            "Expected page seeded from the parser; review the prose before approving."
        )
        split = SYNTHETIC_SPLITS.get(folder.name, "train")
        examples.append(build_example(files=files, split=split, notes=notes))
        report(folder.name, examples[-1])
    return examples


def report(name: str, example: GoldExampleFile) -> None:
    """Log one built example's size and split."""
    logger.info(
        "%-32s %-5s %3d ops %8d bytes",
        name,
        example.split,
        len(example.expected.surface.operations),
        sum(len(text.encode("utf-8")) for text in example.input.files.values()),
    )


def main(argv: list[str] | None = None) -> int:
    """Build the gold set and write it as JSON.

    Returns:
        The process exit code: 0 written, 1 a source or example failed.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT, help="where to write the gold-set JSON"
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE,
        help="where downloaded tarballs are kept",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # Old sources (docopt) trip SyntaxWarnings in ast.parse; they aren't actionable here.
    warnings.simplefilter("ignore", SyntaxWarning)

    try:
        examples = slice_examples(args.cache_dir) + synthetic_examples()
    except BuildError, SourcesError:
        logger.exception("Gold set build failed")
        return 1

    gold_set = GoldSetFile(name=GOLD_SET_NAME, language="python", examples=examples)
    data = gold_set.model_dump_json(indent=1).encode("utf-8")
    if len(data) > MAX_IMPORT_BYTES:
        logger.error(
            "Gold set is %s bytes, over the %s-byte import limit",
            len(data),
            MAX_IMPORT_BYTES,
        )
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)

    counts = {
        split: sum(1 for e in examples if e.split == split)
        for split in ("train", "dev", "test")
    }
    operations = sum(len(e.expected.surface.operations) for e in examples)
    logger.info(
        "Wrote %s examples (%s train, %s dev, %s test; %s operations, %s bytes) to %s",
        len(examples),
        counts["train"],
        counts["dev"],
        counts["test"],
        operations,
        len(data),
        args.out,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
