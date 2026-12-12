# Fails when a freestanding archive references heap, exception, RTTI, stdio or OS symbols.
# Usage: cmake -DNM=<nm> -DARCHIVES=<a1;a2> -P check_freestanding.cmake
if(NOT NM OR NOT ARCHIVES)
  message(FATAL_ERROR "NM and ARCHIVES are required")
endif()

set(forbidden_patterns
  "^malloc$" "^calloc$" "^realloc$" "^free$" "^aligned_alloc$" "^posix_memalign$"
  "^_Znw" "^_Zna" "^_Zdl" "^_Zda"
  "^__cxa_throw$" "^__cxa_allocate_exception$" "^__cxa_begin_catch$" "^__gxx_personality"
  "^_ZTI" "^__dynamic_cast$"
  "printf$" "^puts$" "^fopen$" "^fwrite$" "^_ZSt4cout" "^_ZSt4cerr"
  "^open$" "^read$" "^write$" "^socket$" "^sendto$" "^recvfrom$" "^clock_gettime$"
  "^time$" "^rand$" "^abort$" "^exit$"
)

set(violations "")
foreach(archive IN LISTS ARCHIVES)
  execute_process(
    COMMAND "${NM}" -u "${archive}"
    OUTPUT_VARIABLE undefined
    RESULT_VARIABLE nm_result)
  if(NOT nm_result EQUAL 0)
    message(FATAL_ERROR "nm failed on ${archive}")
  endif()
  string(REPLACE "\n" ";" lines "${undefined}")
  set(seen "")
  foreach(line IN LISTS lines)
    string(STRIP "${line}" line)
    if(line STREQUAL "" OR line MATCHES ":$")
      continue()
    endif()
    string(REGEX REPLACE "^U[ \t]+" "" symbol "${line}")
    list(APPEND seen "${symbol}")
    foreach(pattern IN LISTS forbidden_patterns)
      if(symbol MATCHES "${pattern}")
        list(APPEND violations "${archive}: ${symbol}")
      endif()
    endforeach()
  endforeach()
  list(REMOVE_DUPLICATES seen)
  list(JOIN seen " " seen_text)
  get_filename_component(name "${archive}" NAME)
  message(STATUS "${name} undefined symbols: ${seen_text}")
endforeach()

if(violations)
  list(JOIN violations "\n  " text)
  message(FATAL_ERROR "freestanding violation(s):\n  ${text}")
endif()
message(STATUS "freestanding check passed")
