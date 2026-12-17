"""Minimal Wagtail project for running the prblm-builder test suite."""
import tempfile

SECRET_KEY = "prblm-builder-tests"
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "tests.urls"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True

INSTALLED_APPS = [
    "prblm_builder",
    "prblm_builder.blocks",
    "tests.testapp",
    "tests.examples",
    "wagtail.contrib.settings",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "modelcluster",
    "taggit",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

STATIC_URL = "/static/"
MEDIA_ROOT = tempfile.mkdtemp(prefix="prblm-builder-media-")
MEDIA_URL = "/media/"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast tests

WAGTAIL_SITE_NAME = "prblm-builder tests"
WAGTAILADMIN_BASE_URL = "http://testserver"

# v0.4: Builder page placement + the site's own blocks on the Builder page.
PRBLM_BUILDER_PAGE_PARENTS = ["testapp.RestrictedHome"]
PRBLM_BUILDER_PAGE_EXTRA_BLOCKS = [
    ("note", "tests.testapp.blocks.NoteBlock"),
    # The same block as LandingPage's "card", under another name (matched by class).
    ("site_card", "tests.examples.blocks.CardBlock"),
]

# 2.1: the page canvas (no StreamField) and a listed page whose StreamField isn't "body".
PRBLM_BUILDER_PAGE_CANVAS = ["testapp.CanvasEventPage", "testapp.CanvasMixedPage"]
