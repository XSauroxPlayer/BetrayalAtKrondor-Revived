cmake_minimum_required(VERSION 3.24)
project(krondor_launcher C RC)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

# Krondor.exe: writes the game and DOSBox settings from krondor.ini, then starts the bundled DOSBox Staging.
set(SOURCES launcher.c launcher.manifest)
if(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/build/krondor.ico)
  list(APPEND SOURCES launcher.rc)
endif()
add_executable(launcher WIN32 ${SOURCES})
set_target_properties(launcher PROPERTIES OUTPUT_NAME Krondor)
target_compile_definitions(launcher PRIVATE _CRT_SECURE_NO_WARNINGS)
target_compile_options(launcher PRIVATE /W3 /utf-8)
target_link_libraries(launcher PRIVATE shell32 user32)
