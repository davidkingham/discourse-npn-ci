# frozen_string_literal: true

# name: discourse-npn-ci
# about: Meta-plugin used only by CI to boot all NPN plugins together against Discourse core. Not for production use.
# version: 0.0.1
# authors: David Kingham
# url: https://github.com/davidkingham/discourse-npn-ci

# This plugin intentionally has no runtime behavior. Its about.json declares the
# five discourse-npn-* plugins as test `requiredPlugins`, so CI clones and boots
# all of them together against the latest Discourse core — a production-mirror
# smoke test that catches cross-plugin breakage the per-plugin suites miss.
