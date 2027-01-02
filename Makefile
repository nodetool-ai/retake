# The desktop app and CLI continue to build with Blood directly.
.PHONY: webclap webclap-demo webclap-test webclap-browser-test webclap-export webclap-site webclap-site-test webclap-local webclap-local-test webclap-all clap clap-test vst3 vst3-test

webclap:
	sh webclap/build.sh
	python3 webclap/export.py source

webclap-local:
	sh webclap/build.sh local

webclap/node_modules/.installed: webclap/package.json webclap/package-lock.json
	npm --prefix webclap ci --include=dev --ignore-scripts --no-audit --no-fund
	touch $@

webclap-demo: webclap webclap/node_modules/.installed
	node webclap/demo/build.mjs

webclap-export: webclap-demo
	python3 webclap/export.py bundle

webclap-all: webclap-export webclap-local

webclap-site: webclap-export
	cp build/webclap-assets/catalog.js build/webclap-assets/worklet.js build/webclap-assets/LICENSES.txt docs/webclap/
	cp build/webclap/Retake.wclap docs/webclap/Retake.wclap.wasm
	chmod 644 docs/webclap/Retake.wclap.wasm
	cp build/webclap/Retake-source.zip build/Retake-WebCLAP.zip docs/webclap/

webclap-site-test: webclap/node_modules/.installed
	node site/test.cjs

webclap-test: webclap webclap/node_modules/.installed
	BLOOD_TOOLCHAIN=0.0.29 blood test --release webclap
	node webclap/test/plugin.mjs

webclap-local-test: webclap-local webclap/node_modules/.installed
	node webclap/test/plugin.mjs --local

webclap-browser-test: webclap-demo
	node webclap/test/browser.cjs

clap:
	sh webclap/build-native.sh

clap-test: clap
	$${BLOOD_CC:-clang} -std=c11 -O2 -Wall -Wextra -Werror -pthread -Iwebclap/vendor webclap/test/native.c -ldl -lm -o build/clap/native-test
	./build/clap/native-test

vst3: clap
	sh webclap/build-vst3.sh

vst3-test: vst3
	sh webclap/build-vst3.sh test
