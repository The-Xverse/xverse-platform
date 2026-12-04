*** Keywords ***
Create Reference Machine
    [Arguments]    ${platform}
    Execute Command    mach create "m55-rtl-reference"
    Execute Command    using sysbus
    Execute Command    machine LoadPlatformDescription @${platform}
    Execute Command    ip SimulationFilePathLinux @${LIBRARY}
    Execute Command    sysbus LoadELF @${FIRMWARE}

Word Should Equal
    [Arguments]    ${address}    ${expected}
    ${actual}=    Execute Command    sysbus ReadDoubleWord ${address}
    Should Be Equal As Integers    ${actual}    ${expected}

*** Test Cases ***
Firmware Should Verify Registers And Receive RTL Interrupt
    Create Reference Machine    ${PLATFORM}
    Execute Command    emulation RunFor "0.1"
    Word Should Equal    0x20000000    0x600d600d
    Word Should Equal    0x20000004    1
    Word Should Equal    0x20000008    0x23456789
    Word Should Equal    0x40000014    0x23456789
    Word Should Equal    0x40000018    0
    # A second interval checks that the acknowledged IRQ does not retrigger.
    Execute Command    emulation RunFor "0.01"
    Word Should Equal    0x20000000    0x600d600d
    Word Should Equal    0x20000004    1
    Word Should Equal    0x2000000c    8
    Word Should Equal    0x40000018    0

Disconnected RTL Interrupt Should Fail Firmware
    Create Reference Machine    ${NO_IRQ_PLATFORM}
    Execute Command    emulation RunFor "0.1"
    Word Should Equal    0x20000000    0xbad00008
    Word Should Equal    0x20000004    0
    # RTL still completed. The failure must arise from the missing IRQ path.
    Word Should Equal    0x40000014    0x23456789
    Word Should Equal    0x40000018    1
