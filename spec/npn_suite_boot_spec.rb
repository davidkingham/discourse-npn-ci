# frozen_string_literal: true

# Production-mirror smoke test: if any NPN plugin's plugin.rb raises on load, or
# two plugins collide at boot, the whole Rails app fails to boot and this spec
# never even runs — which is exactly the signal we want from the weekly run.
# The explicit assertion below additionally guards against a plugin silently
# failing to register.
RSpec.describe "NPN plugin suite" do
  it "boots all five NPN plugins together against core" do
    loaded = Discourse.plugins.map { |p| p.metadata.name }

    %w[
      discourse-npn-critique-reply
      discourse-npn-locations
      discourse-npn-revised-critique
      discourse-npn-submissions
      discourse-npn-weekly-challenge
    ].each { |name| expect(loaded).to include(name) }
  end
end
