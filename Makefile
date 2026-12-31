# The desktop app and CLI continue to build with Blood directly.
.PHONY: webclap webclap-demo webclap-test webclap-browser-test webclap-export webclap-site webclap-site-test

webclap:
	sh webclap/build.sh
	python3 webclap/export.py source

webclap/node_modules/.installed: webclap/package.json webclap/package-lock.json
	npm --prefix webclap ci --include=dev --ignore-scripts --no-audit --no-fund
	touch $@

webclap-demo: webclap webclap/node_modules/.installed
	node webclap/demo/build.mjs

webclap-export: webclap-demo
	python3 webclap/export.py bundle

webclap-site: webclap-export
	cp build/webclap-assets/catalog.js build/webclap-assets/worklet.js build/webclap-assets/LICENSES.txt docs/webclap/
	cp build/webclap/Retake.wclap docs/webclap/Retake.wclap.wasm
	chmod 644 docs/webclap/Retake.wclap.wasm
	cp build/webclap/Retake-source.zip build/Retake-WebCLAP.zip docs/webclap/

webclap-site-test: webclap/node_modules/.installed
	node site/test.cjs

webclap-test: webclap webclap/node_modules/.installed
	BLOOD_TOOLCHAIN=0.0.25 blood test webclap
	node webclap/test/plugin.mjs

webclap-browser-test: webclap-demo
	node webclap/test/browser.cjs
