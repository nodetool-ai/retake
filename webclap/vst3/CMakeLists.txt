cmake_minimum_required(VERSION 3.21)
cmake_policy(SET CMP0091 NEW)
if(POLICY CMP0149)
    cmake_policy(SET CMP0149 NEW)
endif()

project(retake-vst3
    VERSION 0.3.0
    LANGUAGES C CXX
    DESCRIPTION "Retake standalone VST3 wrappers (via clap-wrapper)"
)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

get_filename_component(RETAKE_WEBCLAP_DIR "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
get_filename_component(RETAKE_REPO_DIR "${RETAKE_WEBCLAP_DIR}/.." ABSOLUTE)

set(RETAKE_NAMED_LIB "${RETAKE_REPO_DIR}/build/clap/.static/libretake-named.a"
    CACHE FILEPATH "Path to slim named Blood staticlib (libretake-named.a)")
set(RETAKE_PRESETS_LIB "${RETAKE_REPO_DIR}/build/clap/.static/libretake-presets.a"
    CACHE FILEPATH "Path to full preset Blood staticlib (libretake-presets.a)")
set(RETAKE_PRESETS_INC "${RETAKE_REPO_DIR}/build/clap/.static/presets.inc"
    CACHE FILEPATH "Path to generated presets.inc catalog")
set(RETAKE_CLAP_WRAPPER_DIR "${RETAKE_REPO_DIR}/build/vst3-deps/clap-wrapper"
    CACHE PATH "Path to free-audio/clap-wrapper source directory")
set(RETAKE_VST3SDK_DIR "${RETAKE_REPO_DIR}/build/vst3-deps/vst3sdk"
    CACHE PATH "Path to steinbergmedia/vst3sdk source directory")
set(RETAKE_CLAP_DIR "${RETAKE_REPO_DIR}/build/vst3-deps/clap"
    CACHE PATH "Path to free-audio/clap source directory")
set(RETAKE_VST3_OUTPUT_DIR "${CMAKE_BINARY_DIR}/vst3-out"
    CACHE PATH "Directory where .vst3 bundles are emitted")

foreach(_req_file RETAKE_NAMED_LIB RETAKE_PRESETS_LIB RETAKE_PRESETS_INC)
    if(NOT EXISTS "${${_req_file}}")
        message(FATAL_ERROR "Missing required input ${_req_file}: ${${_req_file}}. Run 'sh webclap/build-native.sh' first.")
    endif()
endforeach()

foreach(_req_dir RETAKE_CLAP_WRAPPER_DIR RETAKE_VST3SDK_DIR RETAKE_CLAP_DIR)
    if(NOT EXISTS "${${_req_dir}}")
        message(FATAL_ERROR "Missing required dependency ${_req_dir}: ${${_req_dir}}.")
    endif()
endforeach()

# Configure clap-wrapper strictly offline using our pinned local checkouts.
set(CLAP_WRAPPER_DOWNLOAD_DEPENDENCIES OFF CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_COPY_AFTER_BUILD OFF CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_BUILD_AUV2 OFF CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_BUILD_AUV3 OFF CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_BUILD_AAX OFF CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_BUILD_STANDALONE OFF CACHE BOOL "" FORCE)
set(CLAP_SDK_ROOT "${RETAKE_CLAP_DIR}" CACHE PATH "" FORCE)
set(VST3_SDK_ROOT "${RETAKE_VST3SDK_DIR}" CACHE PATH "" FORCE)

add_subdirectory("${RETAKE_CLAP_WRAPPER_DIR}" "${CMAKE_BINARY_DIR}/clap-wrapper" EXCLUDE_FROM_ALL)

# Bind Clap::Library directly to the statically linked clap_entry symbol inside
# each .vst3 module so bundles are 100% self-contained with zero runtime search
# for external .clap binaries (and immune to RTLD_LOCAL dlsym lookups on Linux).
target_compile_definitions(clap-wrapper-shared-detail PRIVATE STATICALLY_LINKED_CLAP_ENTRY=1)

find_package(Threads REQUIRED)

if(UNIX AND NOT APPLE)
    set(RETAKE_VST3_VERSION_SCRIPT "${CMAKE_BINARY_DIR}/vst3.ver")
    file(WRITE "${RETAKE_VST3_VERSION_SCRIPT}"
        "{\n"
        "  global:\n"
        "    GetPluginFactory;\n"
        "    ModuleEntry;\n"
        "    ModuleExit;\n"
        "  local:\n"
        "    *;\n"
        "};\n"
    )
endif()

function(retake_add_vst3_bundle target_name output_name bundle_id static_lib catalog_file)
    add_library(${target_name} MODULE
        "${RETAKE_WEBCLAP_DIR}/adapter.c"
        "${RETAKE_WEBCLAP_DIR}/catalog.c"
    )
    target_compile_definitions(${target_name} PRIVATE RETAKE_CLAP_NATIVE=1)
    if(NOT "${catalog_file}" STREQUAL "")
        target_compile_definitions(${target_name} PRIVATE "RETAKE_CATALOG_FILE=\"${catalog_file}\"")
    endif()
    target_include_directories(${target_name} PRIVATE "${RETAKE_WEBCLAP_DIR}")
    target_link_libraries(${target_name} PRIVATE "${static_lib}" Threads::Threads)

    if(APPLE)
        target_compile_options(${target_name} PRIVATE
            $<$<COMPILE_LANGUAGE:C>:-fvisibility=hidden -ffunction-sections -fdata-sections>
        )
        target_link_libraries(${target_name} PRIVATE m)
        target_link_options(${target_name} PRIVATE -Wl,-dead_strip)
    elseif(UNIX)
        target_compile_options(${target_name} PRIVATE
            $<$<COMPILE_LANGUAGE:C>:-fvisibility=hidden -ffunction-sections -fdata-sections>
        )
        target_link_libraries(${target_name} PRIVATE m)
        target_link_options(${target_name} PRIVATE
            -Wl,-Bsymbolic
            -Wl,--gc-sections
            -Wl,-u,ModuleEntry
            -Wl,-u,ModuleExit
            "-Wl,--version-script=${RETAKE_VST3_VERSION_SCRIPT}"
        )
    endif()

    target_add_vst3_wrapper(
        TARGET ${target_name}
        OUTPUT_NAME "${output_name}"
        BUNDLE_IDENTIFIER "${bundle_id}"
        BUNDLE_VERSION "${PROJECT_VERSION}"
        ASSET_OUTPUT_DIRECTORY "${RETAKE_VST3_OUTPUT_DIR}"
        WINDOWS_FOLDER_VST3 TRUE
    )
endfunction()

# 1. Slim named instrument collection (51 instruments).
retake_add_vst3_bundle(
    retake_vst3
    "Retake"
    "ai.nodetool.retake.vst3"
    "${RETAKE_NAMED_LIB}"
    ""
)

# 2. Full preset collection (442 self-contained presets).
retake_add_vst3_bundle(
    retake_presets_vst3
    "Retake-Presets"
    "ai.nodetool.retake.presets.vst3"
    "${RETAKE_PRESETS_LIB}"
    "${RETAKE_PRESETS_INC}"
)

# Optional Steinberg VST3 validator build target (uses the same local vst3sdk checkout).
set(RETAKE_VALIDATOR_BUILD_DIR "${CMAKE_BINARY_DIR}/validator-build")
add_custom_target(retake_vst3_validator
    COMMAND ${CMAKE_COMMAND}
        -S "${RETAKE_VST3SDK_DIR}"
        -B "${RETAKE_VALIDATOR_BUILD_DIR}"
        -G "${CMAKE_GENERATOR}"
        -DCMAKE_BUILD_TYPE=Release
        -DSMTG_ENABLE_VSTGUI_SUPPORT=OFF
        -DSMTG_ENABLE_VST3_PLUGIN_EXAMPLES=OFF
        -DSMTG_ENABLE_VST3_HOSTING_EXAMPLES=OFF
        -DSMTG_RUN_VST_VALIDATOR=OFF
        -DSMTG_CREATE_PLUGIN_LINK=OFF
    COMMAND ${CMAKE_COMMAND}
        --build "${RETAKE_VALIDATOR_BUILD_DIR}"
        --config Release
        --target validator
    COMMENT "Building Steinberg VST3 validator"
)
