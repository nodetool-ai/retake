# The desktop app and CLI continue to build with Blood directly.
.PHONY: webclap webclap-demo webclap-test webclap-browser-test

webclap:
	sh webclap/build.sh

webclap/node_modules/.installed: webclap/package.json webclap/package-lock.json
	npm --prefix webclap ci --include=dev --ignore-scripts --no-audit --no-fund
	touch $@

webclap-demo: webclap webclap/node_modules/.installed
	node webclap/demo/build.mjs

webclap-test: webclap webclap/node_modules/.installed
	BLOOD_TOOLCHAIN=0.0.25 blood test webclap
	node webclap/test/plugin.mjs

webclap-browser-test: webclap-demo
	node webclap/test/browser.cjs
