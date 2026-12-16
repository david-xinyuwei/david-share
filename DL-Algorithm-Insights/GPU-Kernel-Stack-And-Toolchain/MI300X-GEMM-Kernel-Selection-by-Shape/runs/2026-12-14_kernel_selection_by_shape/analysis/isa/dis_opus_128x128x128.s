
analysis/isa/module_deepgemm_opus_2.hsaco:	file format elf64-amdgpu

Disassembly of section .text:

0000000000001c00 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942>:
	s_load_dwordx4 s[16:19], s[0:1], 0x0                       // 000000001C00: C00A0400 00000000
	s_load_dwordx2 s[4:5], s[0:1], 0x10                        // 000000001C08: C0060100 00000010
	s_load_dwordx4 s[8:11], s[0:1], 0x18                       // 000000001C10: C00A0200 00000018
	s_load_dword s33, s[0:1], 0x28                             // 000000001C18: C0020840 00000028
	s_load_dwordx4 s[20:23], s[0:1], 0x30                      // 000000001C20: C00A0500 00000030
	s_load_dword s14, s[0:1], 0x40                             // 000000001C28: C0020380 00000040
	v_readfirstlane_b32 s0, v0                                 // 000000001C30: 7E000500
	v_and_b32_e32 v1, 63, v0                                   // 000000001C34: 260200BF
	s_waitcnt lgkmcnt(0)                                       // 000000001C38: BF8CC07F
	s_and_b32 s25, s19, 0xffff                                 // 000000001C3C: 8619FF13 0000FFFF
	s_mov_b32 s31, 0x20000                                     // 000000001C44: BE9F00FF 00020000
	s_mov_b32 s6, -1                                           // 000000001C4C: BE8600C1
	s_mov_b32 s7, s31                                          // 000000001C50: BE87001F
	s_and_b32 s21, s21, 0xffff                                 // 000000001C54: 8615FF15 0000FFFF
	s_bfe_u32 s38, s0, 0x20006                                 // 000000001C5C: 92A6FF00 00020006
	s_lshr_b32 s19, s0, 8                                      // 000000001C64: 8F138800
	s_lshl_b32 s36, s38, 4                                     // 000000001C68: 8E248426
	v_lshrrev_b32_e32 v2, 2, v0                                // 000000001C6C: 20040082
	v_and_b32_e32 v3, 14, v2                                   // 000000001C70: 2606048E
	v_lshlrev_b32_e32 v2, 4, v0                                // 000000001C74: 24040084
	v_and_b32_e32 v2, 0x70, v2                                 // 000000001C78: 260404FF 00000070
	s_getpc_b64 s[0:1]                                         // 000000001C80: BE801C00
	s_add_u32 s0, s0, 0xffffeefc                               // 000000001C84: 8000FF00 FFFFEEFC
	s_addc_u32 s1, s1, -1                                      // 000000001C8C: 8201FF01 FFFFFFFF
	s_load_dword s12, s[0:1], 0x0                              // 000000001C94: C0020300 00000000
	s_add_i32 s0, s36, s19                                     // 000000001C9C: 81001324
	v_add_u32_e32 v3, s0, v3                                   // 000000001CA0: 68060600
	v_mad_u64_u32 v[10:11], s[0:1], v3, s10, v[2:3]            // 000000001CA4: D1E8000A 04081503
	s_waitcnt lgkmcnt(0)                                       // 000000001CAC: BF8CC07F
	s_lshl_b32 s0, s12, 1                                      // 000000001CB0: 8E00810C
	s_mul_i32 s1, s0, s38                                      // 000000001CB4: 92012600
	s_mul_i32 s13, s12, s19                                    // 000000001CB8: 920D130C
	s_add_i32 s13, s1, s13                                     // 000000001CBC: 810D0D01
	v_lshl_add_u32 v1, v1, 4, s13                              // 000000001CC0: D1FD0001 00350901
	v_and_b32_e32 v2, 1, v0                                    // 000000001CC8: 26040081
	v_mul_lo_u32 v3, s12, v2                                   // 000000001CCC: D2850003 0002040C
	v_lshlrev_b32_e32 v4, 6, v0                                // 000000001CD4: 24080086
	v_and_b32_e32 v5, 48, v0                                   // 000000001CD8: 260A00B0
	s_movk_i32 s13, 0x380                                      // 000000001CDC: B00D0380
	v_and_or_b32 v4, v4, s13, v5                               // 000000001CE0: D2010004 04141B04
	v_add3_u32 v5, v3, v4, s1                                  // 000000001CE8: D1FF0005 00060903
	v_add_u32_e32 v6, 64, v5                                   // 000000001CF0: 680C0AC0
	s_mul_i32 s0, s0, s19                                      // 000000001CF4: 92001300
	v_add_u32_e32 v3, s0, v3                                   // 000000001CF8: 68060600
	v_add_u32_e32 v7, v3, v4                                   // 000000001CFC: 680E0903
	v_or_b32_e32 v8, 64, v4                                    // 000000001D00: 281008C0
	v_add_u32_e32 v9, v3, v8                                   // 000000001D04: 68121103
	v_lshl_add_u32 v3, s12, 2, v3                              // 000000001D08: D1FD0003 040D040C
	v_add_u32_e32 v4, v3, v4                                   // 000000001D10: 68080903
	v_add_u32_e32 v3, v3, v8                                   // 000000001D14: 68061103
	v_and_b32_e32 v8, 0x7f, v1                                 // 000000001D18: 261002FF 0000007F
	v_lshrrev_b32_e32 v11, 8, v1                               // 000000001D20: 20160288
	v_and_b32_e32 v11, 4, v11                                  // 000000001D24: 26161684
	v_bfe_u32 v12, v1, 7, 3                                    // 000000001D28: D1C8000C 020D0F01
	v_xor_b32_e32 v11, v12, v11                                // 000000001D30: 2A16170C
	v_lshlrev_b32_e32 v11, 4, v11                              // 000000001D34: 24161684
	v_xor_b32_e32 v8, v11, v8                                  // 000000001D38: 2A10110B
	s_movk_i32 s0, 0xff80                                      // 000000001D3C: B000FF80
	v_and_or_b32 v42, v1, s0, v8                               // 000000001D40: D201002A 04200101
	v_and_b32_e32 v1, 0x7f, v5                                 // 000000001D48: 26020AFF 0000007F
	v_lshrrev_b32_e32 v8, 8, v5                                // 000000001D50: 20100A88
	v_and_b32_e32 v8, 4, v8                                    // 000000001D54: 26101084
	v_bfe_u32 v11, v5, 7, 3                                    // 000000001D58: D1C8000B 020D0F05
	v_xor_b32_e32 v8, v11, v8                                  // 000000001D60: 2A10110B
	v_lshlrev_b32_e32 v8, 4, v8                                // 000000001D64: 24101084
	v_xor_b32_e32 v1, v8, v1                                   // 000000001D68: 2A020308
	v_and_or_b32 v11, v5, s0, v1                               // 000000001D6C: D201000B 04040105
	v_and_b32_e32 v1, 0x7f, v6                                 // 000000001D74: 26020CFF 0000007F
	v_lshrrev_b32_e32 v5, 8, v6                                // 000000001D7C: 200A0C88
	v_and_b32_e32 v5, 4, v5                                    // 000000001D80: 260A0A84
	v_bfe_u32 v8, v6, 7, 3                                     // 000000001D84: D1C80008 020D0F06
	v_xor_b32_e32 v5, v8, v5                                   // 000000001D8C: 2A0A0B08
	v_lshlrev_b32_e32 v5, 4, v5                                // 000000001D90: 240A0A84
	v_xor_b32_e32 v1, v5, v1                                   // 000000001D94: 2A020305
	v_and_or_b32 v36, v6, s0, v1                               // 000000001D98: D2010024 04040106
	v_and_b32_e32 v1, 0x7f, v7                                 // 000000001DA0: 26020EFF 0000007F
	v_lshrrev_b32_e32 v5, 8, v7                                // 000000001DA8: 200A0E88
	v_and_b32_e32 v5, 4, v5                                    // 000000001DAC: 260A0A84
	v_bfe_u32 v6, v7, 7, 3                                     // 000000001DB0: D1C80006 020D0F07
	v_xor_b32_e32 v5, v6, v5                                   // 000000001DB8: 2A0A0B06
	v_lshlrev_b32_e32 v5, 4, v5                                // 000000001DBC: 240A0A84
	v_xor_b32_e32 v1, v5, v1                                   // 000000001DC0: 2A020305
	v_and_or_b32 v37, v7, s0, v1                               // 000000001DC4: D2010025 04040107
	v_and_b32_e32 v1, 0x7f, v9                                 // 000000001DCC: 260212FF 0000007F
	v_lshrrev_b32_e32 v5, 8, v9                                // 000000001DD4: 200A1288
	v_and_b32_e32 v5, 4, v5                                    // 000000001DD8: 260A0A84
	v_bfe_u32 v6, v9, 7, 3                                     // 000000001DDC: D1C80006 020D0F09
	v_xor_b32_e32 v5, v6, v5                                   // 000000001DE4: 2A0A0B06
	v_lshlrev_b32_e32 v5, 4, v5                                // 000000001DE8: 240A0A84
	v_xor_b32_e32 v1, v5, v1                                   // 000000001DEC: 2A020305
	v_and_or_b32 v39, v9, s0, v1                               // 000000001DF0: D2010027 04040109
	v_and_b32_e32 v1, 0x7f, v4                                 // 000000001DF8: 260208FF 0000007F
	v_lshrrev_b32_e32 v5, 8, v4                                // 000000001E00: 200A0888
	v_and_b32_e32 v5, 4, v5                                    // 000000001E04: 260A0A84
	v_bfe_u32 v6, v4, 7, 3                                     // 000000001E08: D1C80006 020D0F04
	v_xor_b32_e32 v5, v6, v5                                   // 000000001E10: 2A0A0B06
	v_lshlrev_b32_e32 v5, 4, v5                                // 000000001E14: 240A0A84
	v_xor_b32_e32 v1, v5, v1                                   // 000000001E18: 2A020305
	v_and_or_b32 v40, v4, s0, v1                               // 000000001E1C: D2010028 04040104
	v_and_b32_e32 v1, 0x7f, v3                                 // 000000001E24: 260206FF 0000007F
	v_lshrrev_b32_e32 v4, 8, v3                                // 000000001E2C: 20080688
	v_and_b32_e32 v4, 4, v4                                    // 000000001E30: 26080884
	v_bfe_u32 v5, v3, 7, 3                                     // 000000001E34: D1C80005 020D0F03
	v_xor_b32_e32 v4, v5, v4                                   // 000000001E3C: 2A080905
	v_lshlrev_b32_e32 v4, 4, v4                                // 000000001E40: 24080884
	v_xor_b32_e32 v1, v4, v1                                   // 000000001E44: 2A020304
	v_and_or_b32 v41, v3, s0, v1                               // 000000001E48: D2010029 04040103
	s_lshl_b32 s34, s3, 7                                      // 000000001E50: 8E228703
	s_lshl_b32 s0, s2, 7                                       // 000000001E54: 8E008702
	s_sub_i32 s15, s8, s34                                     // 000000001E58: 818F2208
	s_mul_i32 s1, s10, s15                                     // 000000001E5C: 92010F0A
	s_cmpk_lt_i32 s15, 0x80                                    // 000000001E60: B30F0080
	s_cselect_b32 s30, s1, -1                                  // 000000001E64: 851EC101
	s_mul_i32 s1, s10, s34                                     // 000000001E68: 9201220A
	s_ashr_i32 s12, s1, 31                                     // 000000001E6C: 900C9F01
	s_add_u32 s28, s16, s1                                     // 000000001E70: 801C0110
	s_addc_u32 s1, s17, s12                                    // 000000001E74: 82010C11
	s_and_b32 s29, s1, 0xffff                                  // 000000001E78: 861DFF01 0000FFFF
	s_mul_i32 s12, s33, s34                                    // 000000001E80: 920C2221
	s_ashr_i32 s13, s12, 31                                    // 000000001E84: 900D9F0C
	s_lshl_b64 s[12:13], s[12:13], 1                           // 000000001E88: 8E8C810C
	s_add_u32 s4, s4, s12                                      // 000000001E8C: 80040C04
	s_addc_u32 s5, s5, s13                                     // 000000001E90: 82050D05
	s_ashr_i32 s1, s0, 31                                      // 000000001E94: 90019F00
	s_lshl_b64 s[0:1], s[0:1], 1                               // 000000001E98: 8E808100
	s_add_u32 s12, s4, s0                                      // 000000001E9C: 800C0004
	s_addc_u32 s0, s5, s1                                      // 000000001EA0: 82000105
	s_and_b32 s13, s0, 0xffff                                  // 000000001EA4: 860DFF00 0000FFFF
	s_mul_i32 s0, s14, s2                                      // 000000001EAC: 9200020E
	s_ashr_i32 s1, s0, 31                                      // 000000001EB0: 90019F00
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000001EB4: 8E808200
	s_add_u32 s4, s22, s0                                      // 000000001EB8: 80040016
	s_addc_u32 s0, s23, s1                                     // 000000001EBC: 82000117
	s_and_b32 s5, s0, 0xffff                                   // 000000001EC0: 8605FF00 0000FFFF
	v_bfe_u32 v1, v0, 2, 4                                     // 000000001EC8: D1C80001 02110500
	v_and_or_b32 v3, v1, 14, s36                               // 000000001ED0: D2010003 00911D01
	v_add_u32_e32 v3, s19, v3                                  // 000000001ED8: 68060613
	s_ashr_i32 s0, s11, 31                                     // 000000001EDC: 90009F0B
	s_lshr_b32 s0, s0, 27                                      // 000000001EE0: 8F009B00
	s_add_i32 s0, s11, s0                                      // 000000001EE4: 8100000B
	s_ashr_i32 s0, s0, 5                                       // 000000001EE8: 90008500
	v_lshrrev_b32_e32 v4, 4, v3                                // 000000001EEC: 20080684
	v_bfe_u32 v5, v0, 1, 2                                     // 000000001EF0: D1C80005 02090300
	v_mul_lo_u32 v4, s0, v4                                    // 000000001EF8: D2850004 00020800
	v_lshlrev_b32_e32 v4, 9, v4                                // 000000001F00: 24080889
	v_lshlrev_b32_e32 v2, 8, v2                                // 000000001F04: 24040488
	v_lshlrev_b32_e32 v3, 4, v3                                // 000000001F08: 24060684
	v_and_b32_e32 v3, 0xf0, v3                                 // 000000001F0C: 260606FF 000000F0
	s_mul_i32 s2, s2, s0                                       // 000000001F14: 92020002
	s_lshl_b32 s1, s2, 3                                       // 000000001F18: 8E018302
	v_or_b32_e32 v6, s1, v5                                    // 000000001F1C: 280C0A01
	v_or3_b32 v2, v4, v2, v3                                   // 000000001F20: D2020002 040E0504
	v_lshl_add_u32 v43, v6, 9, v2                              // 000000001F28: D1FD002B 04091306
	s_lshl_b32 s0, s0, 2                                       // 000000001F30: 8E008200
	s_add_i32 s1, s1, s0                                       // 000000001F34: 81010001
	v_or_b32_e32 v3, s1, v5                                    // 000000001F38: 28060A01
	v_lshl_add_u32 v44, v3, 9, v2                              // 000000001F3C: D1FD002C 04091303
	v_and_b32_e32 v38, 15, v0                                  // 000000001F44: 264C008F
	v_or_b32_e32 v12, s36, v38                                 // 000000001F48: 28184C24
	v_or_b32_e32 v45, s34, v12                                 // 000000001F4C: 285A1822
	s_or_b32 s16, s34, 64                                      // 000000001F50: 8710C022
	s_add_i32 s0, s9, 0x7f                                     // 000000001F54: 8100FF09 0000007F
	s_ashr_i32 s1, s0, 31                                      // 000000001F5C: 90019F00
	s_lshr_b32 s1, s1, 25                                      // 000000001F60: 8F019901
	s_add_i32 s0, s0, s1                                       // 000000001F64: 81000100
	s_ashr_i32 s35, s0, 7                                      // 000000001F68: 90238700
	s_cmp_gt_i32 s15, 64                                       // 000000001F6C: BF02C00F
	v_lshlrev_b32_e32 v46, 2, v45                              // 000000001F70: 245C5A82
	s_mul_i32 s17, s38, 0x480                                  // 000000001F74: 9211FF26 00000480
	s_cbranch_scc0 1112                                        // 000000001F7C: BF840458 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x14e0>
	s_mov_b32 s22, s6                                          // 000000001F80: BE960006
	s_mov_b32 s23, s7                                          // 000000001F84: BE970007
	buffer_load_dword v53, v46, s[20:23], 0 offen              // 000000001F88: E0501000 8005352E
	buffer_load_dword v48, off, s[4:7], 0                      // 000000001F90: E0500000 80013000
	buffer_load_dwordx4 v[2:5], v10, s[28:31], 0 offen         // 000000001F98: E05C1000 8007020A
	s_mov_b32 s24, s18                                         // 000000001FA0: BE980012
	s_mov_b32 s26, s6                                          // 000000001FA4: BE9A0006
	s_mov_b32 s27, s7                                          // 000000001FA8: BE9B0007
	buffer_load_dwordx4 v[6:9], v43, s[24:27], 0 offen         // 000000001FAC: E05C1000 8006062B
	v_or_b32_e32 v12, s16, v12                                 // 000000001FB4: 28181810
	v_cmp_gt_i32_e64 s[0:1], s8, v12                           // 000000001FB8: D0C40000 00021808
	v_mov_b32_e32 v47, 0                                       // 000000001FC0: 7E5E0280
	v_mov_b32_e32 v54, 0                                       // 000000001FC4: 7E6C0280
	s_and_saveexec_b64 s[14:15], s[0:1]                        // 000000001FC8: BE8E2000
	v_lshlrev_b32_e32 v13, 2, v12                              // 000000001FCC: 241A1882
	buffer_load_dword v54, v13, s[20:23], 0 offen              // 000000001FD0: E0501000 8005360D
	s_or_b64 exec, exec, s[14:15]                              // 000000001FD8: 87FE0E7E
	s_lshl_b32 s37, s10, 6                                     // 000000001FDC: 8E25860A
	buffer_load_dwordx4 v[14:17], v10, s[28:31], s37 offen     // 000000001FE0: E05C1000 25070E0A
	s_mov_b32 s24, s18                                         // 000000001FE8: BE980012
	s_mov_b32 s26, s6                                          // 000000001FEC: BE9A0006
	s_mov_b32 s27, s7                                          // 000000001FF0: BE9B0007
	buffer_load_dwordx4 v[18:21], v44, s[24:27], 0 offen       // 000000001FF4: E05C1000 8006122C
	s_waitcnt vmcnt(3)                                         // 000000001FFC: BF8C0F73
	ds_write_b128 v42, v[2:5]                                  // 000000002000: D9BE0000 0000022A
	s_waitcnt vmcnt(2)                                         // 000000002008: BF8C0F72
	ds_write_b128 v42, v[6:9] offset:16384                     // 00000000200C: D9BE4000 0000062A
	s_waitcnt vmcnt(1)                                         // 000000002014: BF8C0F71
	s_cmpk_gt_i32 s9, 0x80                                     // 000000002018: B2090080
	s_cselect_b64 s[10:11], -1, 0                              // 00000000201C: 858A80C1
	s_and_b64 s[14:15], s[10:11], exec                         // 000000002020: 868E7E0A
	s_cselect_b32 s2, s8, 0                                    // 000000002024: 85028008
	v_add_lshl_u32 v2, s2, v45, 2                              // 000000002028: D1FE0002 020A5A02
	ds_write_b128 v42, v[14:17] offset:8192                    // 000000002030: D9BE2000 00000E2A
	s_waitcnt vmcnt(0)                                         // 000000002038: BF8C0F70
	buffer_load_dword v49, v2, s[20:23], 0 offen               // 00000000203C: E0501000 80053102
	ds_write_b128 v42, v[18:21] offset:24576                   // 000000002044: D9BE6000 0000122A
	s_and_saveexec_b64 s[14:15], s[0:1]                        // 00000000204C: BE8E2000
	v_add_lshl_u32 v2, s2, v12, 2                              // 000000002050: D1FE0002 020A1802
	s_mov_b32 s22, s6                                          // 000000002058: BE960006
	s_mov_b32 s23, s7                                          // 00000000205C: BE970007
	buffer_load_dword v47, v2, s[20:23], 0 offen               // 000000002060: E0501000 80052F02
	s_or_b64 exec, exec, s[14:15]                              // 000000002068: 87FE0E7E
	s_waitcnt lgkmcnt(0)                                       // 00000000206C: BF8CC07F
	s_barrier                                                  // 000000002070: BF8A0000
	s_andn2_b64 vcc, exec, s[10:11]                            // 000000002074: 89EA0A7E
	v_mov_b32_e32 v5, 0                                        // 000000002078: 7E0A0280
	s_cbranch_vccnz 252                                        // 00000000207C: BF8700FC <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x870>
	s_mov_b32 s10, 2                                           // 000000002080: BE8A0082
	s_max_i32 s2, s35, 2                                       // 000000002084: 84028223
	s_lshl_b32 s11, s2, 7                                      // 000000002088: 8E0B8702
	v_lshlrev_b32_e32 v50, 2, v38                              // 00000000208C: 24644C82
	s_lshl_b32 s2, s3, 9                                       // 000000002090: 8E028903
	s_lshl_b32 s3, s38, 6                                      // 000000002094: 8E038626
	s_or_b32 s2, s2, s3                                        // 000000002098: 87020302
	s_lshl_b32 s3, s8, 3                                       // 00000000209C: 8E038308
	s_add_i32 s14, s2, s3                                      // 0000000020A0: 810E0302
	s_lshl_b32 s15, s8, 2                                      // 0000000020A4: 8E0F8208
	v_mov_b32_e32 v2, 0                                        // 0000000020A8: 7E040280
	s_movk_i32 s38, 0x80                                       // 0000000020AC: B0260080
	s_mov_b32 s39, 4                                           // 0000000020B0: BEA70084
	s_movk_i32 s40, 0x800                                      // 0000000020B4: B0280800
	v_mov_b32_e32 v55, v48                                     // 0000000020B8: 7E6E0330
	v_mov_b32_e32 v3, v2                                       // 0000000020BC: 7E060302
	v_mov_b32_e32 v34, v2                                      // 0000000020C0: 7E440302
	v_mov_b32_e32 v35, v2                                      // 0000000020C4: 7E460302
	v_mov_b32_e32 v32, v2                                      // 0000000020C8: 7E400302
	v_mov_b32_e32 v33, v2                                      // 0000000020CC: 7E420302
	v_mov_b32_e32 v30, v2                                      // 0000000020D0: 7E3C0302
	v_mov_b32_e32 v31, v2                                      // 0000000020D4: 7E3E0302
	v_mov_b32_e32 v28, v2                                      // 0000000020D8: 7E380302
	v_mov_b32_e32 v29, v2                                      // 0000000020DC: 7E3A0302
	v_mov_b32_e32 v18, v2                                      // 0000000020E0: 7E240302
	v_mov_b32_e32 v19, v2                                      // 0000000020E4: 7E260302
	v_mov_b32_e32 v16, v2                                      // 0000000020E8: 7E200302
	v_mov_b32_e32 v17, v2                                      // 0000000020EC: 7E220302
	v_mov_b32_e32 v14, v2                                      // 0000000020F0: 7E1C0302
	v_mov_b32_e32 v15, v2                                      // 0000000020F4: 7E1E0302
	v_mov_b32_e32 v12, v2                                      // 0000000020F8: 7E180302
	v_mov_b32_e32 v13, v2                                      // 0000000020FC: 7E1A0302
	v_mov_b32_e32 v26, v2                                      // 000000002100: 7E340302
	v_mov_b32_e32 v27, v2                                      // 000000002104: 7E360302
	v_mov_b32_e32 v24, v2                                      // 000000002108: 7E300302
	v_mov_b32_e32 v25, v2                                      // 00000000210C: 7E320302
	v_mov_b32_e32 v22, v2                                      // 000000002110: 7E2C0302
	v_mov_b32_e32 v23, v2                                      // 000000002114: 7E2E0302
	v_mov_b32_e32 v20, v2                                      // 000000002118: 7E280302
	v_mov_b32_e32 v21, v2                                      // 00000000211C: 7E2A0302
	v_mov_b32_e32 v8, v2                                       // 000000002120: 7E100302
	v_mov_b32_e32 v9, v2                                       // 000000002124: 7E120302
	v_mov_b32_e32 v6, v2                                       // 000000002128: 7E0C0302
	v_mov_b32_e32 v7, v2                                       // 00000000212C: 7E0E0302
	v_mov_b32_e32 v4, v2                                       // 000000002130: 7E080302
	v_mov_b32_e32 v5, v2                                       // 000000002134: 7E0A0302
	s_waitcnt vmcnt(0)                                         // 000000002138: BF8C0F70
	v_mov_b32_e32 v51, v49                                     // 00000000213C: 7E660331
	s_cmp_ge_i32 s10, s35                                      // 000000002140: BF03230A
	v_mov_b32_e32 v52, v47                                     // 000000002144: 7E68032F
	s_cbranch_scc1 10                                          // 000000002148: BF85000A <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x574>
	v_add_u32_e32 v48, s14, v50                                // 00000000214C: 6860640E
	s_mov_b32 s22, s6                                          // 000000002150: BE960006
	s_mov_b32 s23, s7                                          // 000000002154: BE970007
	buffer_load_dword v49, v48, s[20:23], 0 offen              // 000000002158: E0501000 80053130
	v_mov_b32_e32 v47, 0                                       // 000000002160: 7E5E0280
	s_and_saveexec_b64 s[2:3], s[0:1]                          // 000000002164: BE822000
	buffer_load_dword v47, v48, s[20:23], 0 offen offset:256   // 000000002168: E0501100 80052F30
	s_or_b64 exec, exec, s[2:3]                                // 000000002170: 87FE027E
	v_mov_b32_e32 v60, s39                                     // 000000002174: 7E780227
	buffer_load_dword v48, v60, s[4:7], 0 offen                // 000000002178: E0501000 8001303C
	buffer_load_dwordx4 v[56:59], v10, s[28:31], s38 offen     // 000000002180: E05C1000 2607380A
	ds_read_b128 v[60:63], v11                                 // 000000002188: D9FE0000 3C00000B
	ds_read_b128 v[64:67], v36                                 // 000000002190: D9FE0000 40000024
	ds_read_b128 v[68:71], v37 offset:16384                    // 000000002198: D9FE4000 44000025
	ds_read_b128 v[72:75], v39 offset:16384                    // 0000000021A0: D9FE4000 48000027
	ds_read_b128 v[76:79], v40 offset:16384                    // 0000000021A8: D9FE4000 4C000028
	ds_read_b128 v[80:83], v41 offset:16384                    // 0000000021B0: D9FE4000 50000029
	v_mul_f32_e32 v108, v53, v55                               // 0000000021B8: 0AD86F35
	v_mul_f32_e32 v110, v55, v54                               // 0000000021BC: 0ADC6D37
	s_waitcnt lgkmcnt(4)                                       // 0000000021C0: BF8CC47F
	s_setprio 1                                                // 0000000021C4: BF8F0001
	s_waitcnt lgkmcnt(3)                                       // 0000000021C8: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[68:69], v[60:61], 0// 0000000021CC: D3F30054 02027944
	s_waitcnt lgkmcnt(1)                                       // 0000000021D4: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[88:91], v[76:77], v[60:61], 0// 0000000021D8: D3F30058 0202794C
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[70:71], v[62:63], v[84:87]// 0000000021E0: D3F30054 05527D46
	v_mfma_f32_16x16x32_fp8_fp8 v[88:91], v[78:79], v[62:63], v[88:91]// 0000000021E8: D3F30058 05627D4E
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[72:73], v[64:65], v[84:87]// 0000000021F0: D3F30054 05528148
	s_waitcnt lgkmcnt(0)                                       // 0000000021F8: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[88:91], v[80:81], v[64:65], v[88:91]// 0000000021FC: D3F30058 05628150
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[74:75], v[66:67], v[84:87]// 000000002204: D3F30054 0552854A
	s_waitcnt lgkmcnt(1)                                       // 00000000220C: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[88:91], v[82:83], v[66:67], v[88:91]// 000000002210: D3F30058 05628552
	s_setprio 0                                                // 000000002218: BF8F0000
	s_mov_b32 s24, s18                                         // 00000000221C: BE980012
	s_mov_b32 s26, s6                                          // 000000002220: BE9A0006
	s_mov_b32 s27, s7                                          // 000000002224: BE9B0007
	buffer_load_dwordx4 v[92:95], v43, s[24:27], s40 offen     // 000000002228: E05C1000 28065C2B
	ds_read_b128 v[96:99], v11 offset:8192                     // 000000002230: D9FE2000 6000000B
	ds_read_b128 v[100:103], v36 offset:8192                   // 000000002238: D9FE2000 64000024
	s_waitcnt vmcnt(1)                                         // 000000002240: BF8C0F71
	ds_write_b128 v42, v[56:59]                                // 000000002244: D9BE0000 0000382A
	v_pk_fma_f32 v[34:35], v[84:85], v[108:109], v[34:35] op_sel_hi:[1,0,1]// 00000000224C: D3B04022 0C8AD954
	v_pk_fma_f32 v[32:33], v[86:87], v[108:109], v[32:33] op_sel_hi:[1,0,1]// 000000002254: D3B04020 0C82D956
	v_pk_fma_f32 v[30:31], v[88:89], v[108:109], v[30:31] op_sel_hi:[1,0,1]// 00000000225C: D3B0401E 0C7AD958
	v_pk_fma_f32 v[28:29], v[90:91], v[108:109], v[28:29] op_sel_hi:[1,0,1]// 000000002264: D3B0401C 0C72D95A
	s_waitcnt lgkmcnt(4)                                       // 00000000226C: BF8CC47F
	s_setprio 1                                                // 000000002270: BF8F0001
	s_waitcnt lgkmcnt(2)                                       // 000000002274: BF8CC27F
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[68:69], v[96:97], 0// 000000002278: D3F30036 0202C144
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[76:77], v[96:97], 0// 000000002280: D3F30054 0202C14C
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[70:71], v[98:99], v[54:57]// 000000002288: D3F30036 04DAC546
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[78:79], v[98:99], v[84:87]// 000000002290: D3F30044 0552C54E
	s_waitcnt lgkmcnt(1)                                       // 000000002298: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[72:73], v[100:101], v[54:57]// 00000000229C: D3F30036 04DAC948
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[80:81], v[100:101], v[68:71]// 0000000022A4: D3F30044 0512C950
	s_waitcnt lgkmcnt(1)                                       // 0000000022AC: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[74:75], v[102:103], v[54:57]// 0000000022B0: D3F30036 04DACD4A
	ds_read_b128 v[72:75], v37 offset:24576                    // 0000000022B8: D9FE6000 48000025
	ds_read_b128 v[76:79], v39 offset:24576                    // 0000000022C0: D9FE6000 4C000027
	ds_read_b128 v[84:87], v40 offset:24576                    // 0000000022C8: D9FE6000 54000028
	ds_read_b128 v[88:91], v41 offset:24576                    // 0000000022D0: D9FE6000 58000029
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[82:83], v[102:103], v[68:71]// 0000000022D8: D3F30044 0512CD52
	s_setprio 0                                                // 0000000022E0: BF8F0000
	s_add_i32 s2, s37, s38                                     // 0000000022E4: 81022625
	buffer_load_dwordx4 v[80:83], v10, s[28:31], s2 offen      // 0000000022E8: E05C1000 0207500A
	buffer_load_dwordx4 v[104:107], v44, s[24:27], s40 offen   // 0000000022F0: E05C1000 2806682C
	v_pk_fma_f32 v[26:27], v[54:55], v[110:111], v[26:27] op_sel_hi:[1,0,1]// 0000000022F8: D3B0401A 0C6ADD36
	v_pk_fma_f32 v[24:25], v[56:57], v[110:111], v[24:25] op_sel_hi:[1,0,1]// 000000002300: D3B04018 0C62DD38
	s_nop 0                                                    // 000000002308: BF800000
	v_pk_fma_f32 v[22:23], v[68:69], v[110:111], v[22:23] op_sel_hi:[1,0,1]// 00000000230C: D3B04016 0C5ADD44
	v_pk_fma_f32 v[20:21], v[70:71], v[110:111], v[20:21] op_sel_hi:[1,0,1]// 000000002314: D3B04014 0C52DD46
	s_waitcnt lgkmcnt(4)                                       // 00000000231C: BF8CC47F
	s_setprio 1                                                // 000000002320: BF8F0001
	s_waitcnt lgkmcnt(3)                                       // 000000002324: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[72:73], v[60:61], 0// 000000002328: D3F30036 02027948
	s_waitcnt lgkmcnt(1)                                       // 000000002330: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[84:85], v[60:61], 0// 000000002334: D3F3003A 02027954
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[74:75], v[62:63], v[54:57]// 00000000233C: D3F30036 04DA7D4A
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[86:87], v[62:63], v[58:61]// 000000002344: D3F3003A 04EA7D56
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[76:77], v[64:65], v[54:57]// 00000000234C: D3F30036 04DA814C
	s_waitcnt lgkmcnt(0)                                       // 000000002354: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[88:89], v[64:65], v[58:61]// 000000002358: D3F3003A 04EA8158
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[78:79], v[66:67], v[54:57]// 000000002360: D3F30036 04DA854E
	s_waitcnt lgkmcnt(1)                                       // 000000002368: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[90:91], v[66:67], v[58:61]// 00000000236C: D3F3003A 04EA855A
	s_setprio 0                                                // 000000002374: BF8F0000
	s_waitcnt vmcnt(2)                                         // 000000002378: BF8C0F72
	ds_write_b128 v42, v[92:95] offset:16384                   // 00000000237C: D9BE4000 00005C2A
	s_nop 1                                                    // 000000002384: BF800001
	v_pk_fma_f32 v[18:19], v[54:55], v[108:109], v[18:19] op_sel_hi:[1,0,1]// 000000002388: D3B04012 0C4AD936
	v_pk_fma_f32 v[16:17], v[56:57], v[108:109], v[16:17] op_sel_hi:[1,0,1]// 000000002390: D3B04010 0C42D938
	v_pk_fma_f32 v[14:15], v[58:59], v[108:109], v[14:15] op_sel_hi:[1,0,1]// 000000002398: D3B0400E 0C3AD93A
	v_pk_fma_f32 v[12:13], v[60:61], v[108:109], v[12:13] op_sel_hi:[1,0,1]// 0000000023A0: D3B0400C 0C32D93C
	s_waitcnt vmcnt(1)                                         // 0000000023A8: BF8C0F71
	ds_write_b128 v42, v[80:83] offset:8192                    // 0000000023AC: D9BE2000 0000502A
	s_setprio 1                                                // 0000000023B4: BF8F0001
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[72:73], v[96:97], 0// 0000000023B8: D3F30036 0202C148
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[84:85], v[96:97], 0// 0000000023C0: D3F3003A 0202C154
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[74:75], v[98:99], v[54:57]// 0000000023C8: D3F30036 04DAC54A
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[86:87], v[98:99], v[58:61]// 0000000023D0: D3F3003A 04EAC556
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[76:77], v[100:101], v[54:57]// 0000000023D8: D3F30036 04DAC94C
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[88:89], v[100:101], v[58:61]// 0000000023E0: D3F3003A 04EAC958
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[78:79], v[102:103], v[54:57]// 0000000023E8: D3F30036 04DACD4E
	s_waitcnt lgkmcnt(1)                                       // 0000000023F0: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[90:91], v[102:103], v[58:61]// 0000000023F4: D3F3003A 04EACD5A
	s_setprio 0                                                // 0000000023FC: BF8F0000
	s_waitcnt vmcnt(0)                                         // 000000002400: BF8C0F70
	ds_write_b128 v42, v[104:107] offset:24576                 // 000000002404: D9BE6000 0000682A
	s_waitcnt lgkmcnt(1)                                       // 00000000240C: BF8CC17F
	s_barrier                                                  // 000000002410: BF8A0000
	v_pk_fma_f32 v[8:9], v[54:55], v[110:111], v[8:9] op_sel_hi:[1,0,1]// 000000002414: D3B04008 0C22DD36
	v_pk_fma_f32 v[6:7], v[56:57], v[110:111], v[6:7] op_sel_hi:[1,0,1]// 00000000241C: D3B04006 0C1ADD38
	v_pk_fma_f32 v[4:5], v[58:59], v[110:111], v[4:5] op_sel_hi:[1,0,1]// 000000002424: D3B04004 0C12DD3A
	s_addk_i32 s38, 0x80                                       // 00000000242C: B7260080
	s_add_i32 s39, s39, 4                                      // 000000002430: 81278427
	s_addk_i32 s40, 0x800                                      // 000000002434: B7280800
	s_add_i32 s14, s14, s15                                    // 000000002438: 810E0F0E
	s_add_i32 s10, s10, 1                                      // 00000000243C: 810A810A
	s_cmp_eq_u32 s11, s38                                      // 000000002440: BF06260B
	v_pk_fma_f32 v[2:3], v[60:61], v[110:111], v[2:3] op_sel_hi:[1,0,1]// 000000002444: D3B04002 0C0ADD3C
	s_cbranch_scc1 41                                          // 00000000244C: BF850029 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x8f4>
	v_mov_b32_e32 v55, v48                                     // 000000002450: 7E6E0330
	v_mov_b32_e32 v54, v52                                     // 000000002454: 7E6C0334
	v_mov_b32_e32 v53, v51                                     // 000000002458: 7E6A0333
	v_mov_b32_e32 v51, v49                                     // 00000000245C: 7E660331
	s_cmp_ge_i32 s10, s35                                      // 000000002460: BF03230A
	v_mov_b32_e32 v52, v47                                     // 000000002464: 7E68032F
	s_cbranch_scc0 65336                                       // 000000002468: BF84FF38 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x54c>
	s_branch 65345                                             // 00000000246C: BF82FF41 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x574>
	v_mov_b32_e32 v4, v5                                       // 000000002470: 7E080305
	v_mov_b32_e32 v7, v5                                       // 000000002474: 7E0E0305
	v_mov_b32_e32 v6, v5                                       // 000000002478: 7E0C0305
	v_mov_b32_e32 v9, v5                                       // 00000000247C: 7E120305
	v_mov_b32_e32 v8, v5                                       // 000000002480: 7E100305
	v_mov_b32_e32 v21, v5                                      // 000000002484: 7E2A0305
	v_mov_b32_e32 v20, v5                                      // 000000002488: 7E280305
	v_mov_b32_e32 v23, v5                                      // 00000000248C: 7E2E0305
	v_mov_b32_e32 v22, v5                                      // 000000002490: 7E2C0305
	v_mov_b32_e32 v25, v5                                      // 000000002494: 7E320305
	v_mov_b32_e32 v24, v5                                      // 000000002498: 7E300305
	v_mov_b32_e32 v27, v5                                      // 00000000249C: 7E360305
	v_mov_b32_e32 v26, v5                                      // 0000000024A0: 7E340305
	v_mov_b32_e32 v13, v5                                      // 0000000024A4: 7E1A0305
	v_mov_b32_e32 v12, v5                                      // 0000000024A8: 7E180305
	v_mov_b32_e32 v15, v5                                      // 0000000024AC: 7E1E0305
	v_mov_b32_e32 v14, v5                                      // 0000000024B0: 7E1C0305
	v_mov_b32_e32 v17, v5                                      // 0000000024B4: 7E220305
	v_mov_b32_e32 v16, v5                                      // 0000000024B8: 7E200305
	v_mov_b32_e32 v19, v5                                      // 0000000024BC: 7E260305
	v_mov_b32_e32 v18, v5                                      // 0000000024C0: 7E240305
	v_mov_b32_e32 v29, v5                                      // 0000000024C4: 7E3A0305
	v_mov_b32_e32 v28, v5                                      // 0000000024C8: 7E380305
	v_mov_b32_e32 v31, v5                                      // 0000000024CC: 7E3E0305
	v_mov_b32_e32 v30, v5                                      // 0000000024D0: 7E3C0305
	v_mov_b32_e32 v33, v5                                      // 0000000024D4: 7E420305
	v_mov_b32_e32 v32, v5                                      // 0000000024D8: 7E400305
	v_mov_b32_e32 v35, v5                                      // 0000000024DC: 7E460305
	v_mov_b32_e32 v34, v5                                      // 0000000024E0: 7E440305
	v_mov_b32_e32 v3, v5                                       // 0000000024E4: 7E060305
	v_mov_b32_e32 v2, v5                                       // 0000000024E8: 7E040305
	v_mov_b32_e32 v52, v54                                     // 0000000024EC: 7E680336
	v_mov_b32_e32 v51, v53                                     // 0000000024F0: 7E660335
	ds_read_b128 v[54:57], v11                                 // 0000000024F4: D9FE0000 3600000B
	ds_read_b128 v[58:61], v11 offset:8192                     // 0000000024FC: D9FE2000 3A00000B
	ds_read_b128 v[62:65], v36                                 // 000000002504: D9FE0000 3E000024
	ds_read_b128 v[66:69], v36 offset:8192                     // 00000000250C: D9FE2000 42000024
	ds_read_b128 v[70:73], v37 offset:16384                    // 000000002514: D9FE4000 46000025
	ds_read_b128 v[74:77], v37 offset:24576                    // 00000000251C: D9FE6000 4A000025
	ds_read_b128 v[78:81], v39 offset:16384                    // 000000002524: D9FE4000 4E000027
	ds_read_b128 v[82:85], v39 offset:24576                    // 00000000252C: D9FE6000 52000027
	ds_read_b128 v[86:89], v40 offset:16384                    // 000000002534: D9FE4000 56000028
	ds_read_b128 v[90:93], v40 offset:24576                    // 00000000253C: D9FE6000 5A000028
	ds_read_b128 v[94:97], v41 offset:16384                    // 000000002544: D9FE4000 5E000029
	ds_read_b128 v[98:101], v41 offset:24576                   // 00000000254C: D9FE6000 62000029
	v_mul_f32_e32 v106, v51, v48                               // 000000002554: 0AD46133
	v_mul_f32_e32 v108, v48, v52                               // 000000002558: 0AD86930
	s_waitcnt lgkmcnt(4)                                       // 00000000255C: BF8CC47F
	s_setprio 1                                                // 000000002560: BF8F0001
	s_waitcnt vmcnt(0)                                         // 000000002564: BF8C0F70
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[70:71], v[54:55], 0// 000000002568: D3F30030 02026D46
	s_waitcnt lgkmcnt(3)                                       // 000000002570: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[86:87], v[54:55], 0// 000000002574: D3F30066 02026D56
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[72:73], v[56:57], v[48:51]// 00000000257C: D3F30030 04C27148
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[88:89], v[56:57], v[102:105]// 000000002584: D3F30066 059A7158
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[78:79], v[62:63], v[48:51]// 00000000258C: D3F30030 04C27D4E
	s_waitcnt lgkmcnt(1)                                       // 000000002594: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[94:95], v[62:63], v[102:105]// 000000002598: D3F30066 059A7D5E
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[80:81], v[64:65], v[48:51]// 0000000025A0: D3F30030 04C28150
	s_waitcnt lgkmcnt(1)                                       // 0000000025A8: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[96:97], v[64:65], v[102:105]// 0000000025AC: D3F30066 059A8160
	s_setprio 0                                                // 0000000025B4: BF8F0000
	s_nop 3                                                    // 0000000025B8: BF800003
	v_pk_fma_f32 v[34:35], v[48:49], v[106:107], v[34:35] op_sel_hi:[1,0,1]// 0000000025BC: D3B04022 0C8AD530
	v_pk_fma_f32 v[32:33], v[50:51], v[106:107], v[32:33] op_sel_hi:[1,0,1]// 0000000025C4: D3B04020 0C82D532
	v_pk_fma_f32 v[30:31], v[102:103], v[106:107], v[30:31] op_sel_hi:[1,0,1]// 0000000025CC: D3B0401E 0C7AD566
	v_pk_fma_f32 v[28:29], v[104:105], v[106:107], v[28:29] op_sel_hi:[1,0,1]// 0000000025D4: D3B0401C 0C72D568
	s_setprio 1                                                // 0000000025DC: BF8F0001
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[70:71], v[58:59], 0// 0000000025E0: D3F30030 02027546
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[86:87], v[58:59], 0// 0000000025E8: D3F30066 02027556
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[72:73], v[60:61], v[48:51]// 0000000025F0: D3F30030 04C27948
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[88:89], v[60:61], v[102:105]// 0000000025F8: D3F30046 059A7958
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[78:79], v[66:67], v[48:51]// 000000002600: D3F30030 04C2854E
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[94:95], v[66:67], v[70:73]// 000000002608: D3F30046 051A855E
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[80:81], v[68:69], v[48:51]// 000000002610: D3F30030 04C28950
	s_waitcnt lgkmcnt(1)                                       // 000000002618: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[96:97], v[68:69], v[70:73]// 00000000261C: D3F30046 051A8960
	s_setprio 0                                                // 000000002624: BF8F0000
	s_nop 3                                                    // 000000002628: BF800003
	v_pk_fma_f32 v[26:27], v[48:49], v[108:109], v[26:27] op_sel_hi:[1,0,1]// 00000000262C: D3B0401A 0C6AD930
	v_pk_fma_f32 v[24:25], v[50:51], v[108:109], v[24:25] op_sel_hi:[1,0,1]// 000000002634: D3B04018 0C62D932
	v_pk_fma_f32 v[22:23], v[70:71], v[108:109], v[22:23] op_sel_hi:[1,0,1]// 00000000263C: D3B04016 0C5AD946
	v_pk_fma_f32 v[20:21], v[72:73], v[108:109], v[20:21] op_sel_hi:[1,0,1]// 000000002644: D3B04014 0C52D948
	s_setprio 1                                                // 00000000264C: BF8F0001
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[74:75], v[54:55], 0// 000000002650: D3F30030 02026D4A
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[90:91], v[54:55], 0// 000000002658: D3F30034 02026D5A
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[76:77], v[56:57], v[48:51]// 000000002660: D3F30030 04C2714C
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[92:93], v[56:57], v[52:55]// 000000002668: D3F30034 04D2715C
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[82:83], v[62:63], v[48:51]// 000000002670: D3F30030 04C27D52
	s_waitcnt lgkmcnt(0)                                       // 000000002678: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[98:99], v[62:63], v[52:55]// 00000000267C: D3F30034 04D27D62
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[84:85], v[64:65], v[48:51]// 000000002684: D3F30030 04C28154
	s_waitcnt lgkmcnt(1)                                       // 00000000268C: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[100:101], v[64:65], v[52:55]// 000000002690: D3F30034 04D28164
	s_setprio 0                                                // 000000002698: BF8F0000
	s_nop 3                                                    // 00000000269C: BF800003
	v_pk_fma_f32 v[18:19], v[48:49], v[106:107], v[18:19] op_sel_hi:[1,0,1]// 0000000026A0: D3B04012 0C4AD530
	v_pk_fma_f32 v[16:17], v[50:51], v[106:107], v[16:17] op_sel_hi:[1,0,1]// 0000000026A8: D3B04010 0C42D532
	v_pk_fma_f32 v[14:15], v[52:53], v[106:107], v[14:15] op_sel_hi:[1,0,1]// 0000000026B0: D3B0400E 0C3AD534
	v_pk_fma_f32 v[12:13], v[54:55], v[106:107], v[12:13] op_sel_hi:[1,0,1]// 0000000026B8: D3B0400C 0C32D536
	s_setprio 1                                                // 0000000026C0: BF8F0001
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[74:75], v[58:59], 0// 0000000026C4: D3F30030 0202754A
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[90:91], v[58:59], 0// 0000000026CC: D3F30034 0202755A
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[76:77], v[60:61], v[48:51]// 0000000026D4: D3F30030 04C2794C
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[92:93], v[60:61], v[52:55]// 0000000026DC: D3F30034 04D2795C
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[82:83], v[66:67], v[48:51]// 0000000026E4: D3F30030 04C28552
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[98:99], v[66:67], v[52:55]// 0000000026EC: D3F30034 04D28562
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[84:85], v[68:69], v[48:51]// 0000000026F4: D3F30030 04C28954
	s_waitcnt lgkmcnt(1)                                       // 0000000026FC: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[100:101], v[68:69], v[52:55]// 000000002700: D3F30034 04D28964
	s_setprio 0                                                // 000000002708: BF8F0000
	s_nop 3                                                    // 00000000270C: BF800003
	v_pk_fma_f32 v[8:9], v[48:49], v[108:109], v[8:9] op_sel_hi:[1,0,1]// 000000002710: D3B04008 0C22D930
	v_pk_fma_f32 v[6:7], v[50:51], v[108:109], v[6:7] op_sel_hi:[1,0,1]// 000000002718: D3B04006 0C1AD932
	v_pk_fma_f32 v[4:5], v[52:53], v[108:109], v[4:5] op_sel_hi:[1,0,1]// 000000002720: D3B04004 0C12D934
	v_pk_fma_f32 v[2:3], v[54:55], v[108:109], v[2:3] op_sel_hi:[1,0,1]// 000000002728: D3B04002 0C0AD936
	s_barrier                                                  // 000000002730: BF8A0000
	s_lshl_b32 s0, s19, 4                                      // 000000002734: 8E008413
	v_and_b32_e32 v47, 12, v1                                  // 000000002738: 265E028C
	s_movk_i32 s1, 0x48                                        // 00000000273C: B0010048
	v_mad_u32_u24 v47, v38, s1, v47                            // 000000002740: D1C3002F 04BC0326
	s_add_i32 s1, s17, s0                                      // 000000002748: 81010011
	s_movk_i32 s0, 0x80                                        // 00000000274C: B0000080
	s_add_i32 s2, s34, 0x80                                    // 000000002750: 8102FF22 00000080
	s_cmp_gt_i32 s2, s8                                        // 000000002758: BF020802
	v_add_lshl_u32 v47, s1, v47, 1                             // 00000000275C: D1FE002F 02065E01
	s_cbranch_scc1 610                                         // 000000002764: BF850262 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x14f0>
	v_lshlrev_b32_e32 v48, 3, v0                               // 000000002768: 24600083
	v_lshrrev_b32_e32 v54, 3, v0                               // 00000000276C: 206C0083
	v_and_b32_e32 v56, 56, v48                                 // 000000002770: 267060B8
	v_mul_u32_u24_e32 v48, 0x48, v54                           // 000000002774: 10606CFF 00000048
	v_add_lshl_u32 v57, v48, v56, 1                            // 00000000277C: D1FE0039 02067130
	s_mov_b32 s1, 0x7060302                                    // 000000002784: BE8100FF 07060302
	v_perm_b32 v49, v33, v32, s1                               // 00000000278C: D1ED0031 00064121
	v_perm_b32 v48, v35, v34, s1                               // 000000002794: D1ED0030 00064523
	v_perm_b32 v51, v17, v16, s1                               // 00000000279C: D1ED0033 00062111
	v_perm_b32 v50, v19, v18, s1                               // 0000000027A4: D1ED0032 00062513
	v_perm_b32 v53, v29, v28, s1                               // 0000000027AC: D1ED0035 0006391D
	v_perm_b32 v52, v31, v30, s1                               // 0000000027B4: D1ED0034 00063D1F
	ds_write2_b64 v47, v[48:49], v[52:53] offset1:8            // 0000000027BC: D89C0800 0034302F
	v_perm_b32 v49, v13, v12, s1                               // 0000000027C4: D1ED0031 0006190D
	v_perm_b32 v48, v15, v14, s1                               // 0000000027CC: D1ED0030 00061D0F
	v_add_u32_e32 v58, 0x4000, v47                             // 0000000027D4: 68745EFF 00004000
	ds_write2_b64 v58, v[50:51], v[48:49] offset1:8            // 0000000027DC: D89C0800 0030323A
	s_waitcnt lgkmcnt(0)                                       // 0000000027E4: BF8CC07F
	s_barrier                                                  // 0000000027E8: BF8A0000
	v_mul_lo_u32 v59, s33, v54                                 // 0000000027EC: D285003B 00026C21
	ds_read_b128 v[48:51], v57                                 // 0000000027F4: D9FE0000 30000039
	ds_read_b128 v[52:55], v57 offset:16384                    // 0000000027FC: D9FE4000 34000039
	v_add_lshl_u32 v56, v59, v56, 1                            // 000000002804: D1FE0038 0206713B
	s_mov_b32 s14, s6                                          // 00000000280C: BE8E0006
	s_mov_b32 s15, s7                                          // 000000002810: BE8F0007
	s_waitcnt lgkmcnt(1)                                       // 000000002814: BF8CC17F
	buffer_store_dwordx4 v[48:51], v56, s[12:15], 0 offen sc0 nt// 000000002818: E07E5000 80033038
	s_waitcnt lgkmcnt(0)                                       // 000000002820: BF8CC07F
	buffer_store_dwordx4 v[52:55], v56, s[12:15], s0 offen sc0 nt// 000000002824: E07E5000 00033438
	s_waitcnt lgkmcnt(0)                                       // 00000000282C: BF8CC07F
	s_barrier                                                  // 000000002830: BF8A0000
	v_perm_b32 v49, v25, v24, s1                               // 000000002834: D1ED0031 00063119
	v_perm_b32 v48, v27, v26, s1                               // 00000000283C: D1ED0030 0006351B
	v_perm_b32 v51, v7, v6, s1                                 // 000000002844: D1ED0033 00060D07
	v_perm_b32 v50, v9, v8, s1                                 // 00000000284C: D1ED0032 00061109
	v_perm_b32 v53, v21, v20, s1                               // 000000002854: D1ED0035 00062915
	v_perm_b32 v52, v23, v22, s1                               // 00000000285C: D1ED0034 00062D17
	ds_write2_b64 v47, v[48:49], v[52:53] offset1:8            // 000000002864: D89C0800 0034302F
	v_perm_b32 v49, v3, v2, s1                                 // 00000000286C: D1ED0031 00060503
	v_perm_b32 v48, v5, v4, s1                                 // 000000002874: D1ED0030 00060905
	ds_write2_b64 v58, v[50:51], v[48:49] offset1:8            // 00000000287C: D89C0800 0030323A
	s_waitcnt lgkmcnt(0)                                       // 000000002884: BF8CC07F
	s_barrier                                                  // 000000002888: BF8A0000
	ds_read_b128 v[48:51], v57                                 // 00000000288C: D9FE0000 30000039
	ds_read_b128 v[52:55], v57 offset:16384                    // 000000002894: D9FE4000 34000039
	s_lshl_b32 s0, s33, 7                                      // 00000000289C: 8E008721
	s_waitcnt lgkmcnt(1)                                       // 0000000028A0: BF8CC17F
	buffer_store_dwordx4 v[48:51], v56, s[12:15], s0 offen sc0 nt// 0000000028A4: E07E5000 00033038
	s_addk_i32 s0, 0x80                                        // 0000000028AC: B7000080
	s_waitcnt lgkmcnt(0)                                       // 0000000028B0: BF8CC07F
	buffer_store_dwordx4 v[52:55], v56, s[12:15], s0 offen sc0 nt// 0000000028B4: E07E5000 00033438
	s_mov_b64 s[0:1], -1                                       // 0000000028BC: BE8001C1
	s_mov_b64 vcc, exec                                        // 0000000028C0: BEEA017E
	s_cbranch_execnz 105                                       // 0000000028C4: BF890069 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xe6c>
	v_lshrrev_b32_e32 v50, 3, v0                               // 0000000028C8: 20640083
	v_or_b32_e32 v49, s34, v50                                 // 0000000028CC: 28626422
	v_lshlrev_b32_e32 v48, 3, v0                               // 0000000028D0: 24600083
	v_and_b32_e32 v51, 56, v48                                 // 0000000028D4: 266660B8
	v_mul_u32_u24_e32 v48, 0x48, v50                           // 0000000028D8: 106064FF 00000048
	v_add_lshl_u32 v48, v48, v51, 1                            // 0000000028E0: D1FE0030 02066730
	s_mov_b32 s2, 0x7060302                                    // 0000000028E8: BE8200FF 07060302
	v_perm_b32 v33, v33, v32, s2                               // 0000000028F0: D1ED0021 000A4121
	v_perm_b32 v32, v35, v34, s2                               // 0000000028F8: D1ED0020 000A4523
	v_perm_b32 v17, v17, v16, s2                               // 000000002900: D1ED0011 000A2111
	v_perm_b32 v16, v19, v18, s2                               // 000000002908: D1ED0010 000A2513
	v_perm_b32 v19, v29, v28, s2                               // 000000002910: D1ED0013 000A391D
	v_perm_b32 v18, v31, v30, s2                               // 000000002918: D1ED0012 000A3D1F
	ds_write2_b64 v47, v[32:33], v[18:19] offset1:8            // 000000002920: D89C0800 0012202F
	v_perm_b32 v13, v13, v12, s2                               // 000000002928: D1ED000D 000A190D
	v_perm_b32 v12, v15, v14, s2                               // 000000002930: D1ED000C 000A1D0F
	v_add_u32_e32 v14, 0x4000, v47                             // 000000002938: 681C5EFF 00004000
	ds_write2_b64 v14, v[16:17], v[12:13] offset1:8            // 000000002940: D89C0800 000C100E
	s_waitcnt lgkmcnt(0)                                       // 000000002948: BF8CC07F
	s_barrier                                                  // 00000000294C: BF8A0000
	v_cmp_gt_i32_e32 vcc, s8, v49                              // 000000002950: 7D886208
	v_mul_lo_u32 v12, s33, v50                                 // 000000002954: D285000C 00026421
	v_add_lshl_u32 v12, v12, v51, 1                            // 00000000295C: D1FE000C 0206670C
	s_and_saveexec_b64 s[2:3], vcc                             // 000000002964: BE82206A
	s_cbranch_execz 13                                         // 000000002968: BF88000D <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xda0>
	ds_read_b128 v[14:17], v48                                 // 00000000296C: D9FE0000 0E000030
	ds_read_b128 v[28:31], v48 offset:16384                    // 000000002974: D9FE4000 1C000030
	s_mov_b32 s14, s6                                          // 00000000297C: BE8E0006
	s_mov_b32 s15, s7                                          // 000000002980: BE8F0007
	s_movk_i32 s10, 0x80                                       // 000000002984: B00A0080
	s_waitcnt lgkmcnt(1)                                       // 000000002988: BF8CC17F
	buffer_store_dwordx4 v[14:17], v12, s[12:15], 0 offen sc0 nt// 00000000298C: E07E5000 80030E0C
	s_waitcnt lgkmcnt(0)                                       // 000000002994: BF8CC07F
	buffer_store_dwordx4 v[28:31], v12, s[12:15], s10 offen sc0 nt// 000000002998: E07E5000 0A031C0C
	s_or_b64 exec, exec, s[2:3]                                // 0000000029A0: 87FE027E
	s_waitcnt lgkmcnt(0)                                       // 0000000029A4: BF8CC07F
	s_cmp_ge_i32 s16, s8                                       // 0000000029A8: BF030810
	s_barrier                                                  // 0000000029AC: BF8A0000
	s_cbranch_scc1 46                                          // 0000000029B0: BF85002E <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xe6c>
	s_mov_b32 s0, 0x7060302                                    // 0000000029B4: BE8000FF 07060302
	v_perm_b32 v15, v25, v24, s0                               // 0000000029BC: D1ED000F 00023119
	v_perm_b32 v14, v27, v26, s0                               // 0000000029C4: D1ED000E 0002351B
	v_perm_b32 v7, v7, v6, s0                                  // 0000000029CC: D1ED0007 00020D07
	v_perm_b32 v6, v9, v8, s0                                  // 0000000029D4: D1ED0006 00021109
	v_perm_b32 v9, v21, v20, s0                                // 0000000029DC: D1ED0009 00022915
	v_perm_b32 v8, v23, v22, s0                                // 0000000029E4: D1ED0008 00022D17
	ds_write2_b64 v47, v[14:15], v[8:9] offset1:8              // 0000000029EC: D89C0800 00080E2F
	v_perm_b32 v3, v3, v2, s0                                  // 0000000029F4: D1ED0003 00020503
	v_perm_b32 v2, v5, v4, s0                                  // 0000000029FC: D1ED0002 00020905
	v_add_u32_e32 v4, 0x4000, v47                              // 000000002A04: 68085EFF 00004000
	ds_write2_b64 v4, v[6:7], v[2:3] offset1:8                 // 000000002A0C: D89C0800 00020604
	s_waitcnt lgkmcnt(0)                                       // 000000002A14: BF8CC07F
	s_barrier                                                  // 000000002A18: BF8A0000
	v_add_u32_e32 v2, 64, v49                                  // 000000002A1C: 680462C0
	v_cmp_gt_i32_e32 vcc, s8, v2                               // 000000002A20: 7D880408
	s_and_saveexec_b64 s[0:1], vcc                             // 000000002A24: BE80206A
	s_cbranch_execz 14                                         // 000000002A28: BF88000E <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xe64>
	ds_read_b128 v[2:5], v48                                   // 000000002A2C: D9FE0000 02000030
	ds_read_b128 v[6:9], v48 offset:16384                      // 000000002A34: D9FE4000 06000030
	s_lshl_b32 s2, s33, 7                                      // 000000002A3C: 8E028721
	s_mov_b32 s14, s6                                          // 000000002A40: BE8E0006
	s_mov_b32 s15, s7                                          // 000000002A44: BE8F0007
	s_waitcnt lgkmcnt(1)                                       // 000000002A48: BF8CC17F
	buffer_store_dwordx4 v[2:5], v12, s[12:15], s2 offen sc0 nt// 000000002A4C: E07E5000 0203020C
	s_addk_i32 s2, 0x80                                        // 000000002A54: B7020080
	s_waitcnt lgkmcnt(0)                                       // 000000002A58: BF8CC07F
	buffer_store_dwordx4 v[6:9], v12, s[12:15], s2 offen sc0 nt// 000000002A5C: E07E5000 0203060C
	s_or_b64 exec, exec, s[0:1]                                // 000000002A64: 87FE007E
	s_mov_b64 s[0:1], -1                                       // 000000002A68: BE8001C1
	s_mov_b64 vcc, 0                                           // 000000002A6C: BEEA0180
	s_branch 407                                               // 000000002A70: BF820197 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x14d0>
	v_cmp_gt_i32_e32 vcc, s8, v45                              // 000000002A74: 7D885A08
	v_mov_b32_e32 v2, 0                                        // 000000002A78: 7E040280
	v_mov_b32_e32 v4, 0                                        // 000000002A7C: 7E080280
	s_and_saveexec_b64 s[2:3], vcc                             // 000000002A80: BE82206A
	s_mov_b32 s22, s6                                          // 000000002A84: BE960006
	s_mov_b32 s23, s7                                          // 000000002A88: BE970007
	buffer_load_dword v4, v46, s[20:23], 0 offen               // 000000002A8C: E0501000 8005042E
	s_or_b64 exec, exec, s[2:3]                                // 000000002A94: 87FE027E
	buffer_load_dwordx4 v[6:9], v10, s[28:31], 0 offen         // 000000002A98: E05C1000 8007060A
	s_mov_b32 s24, s18                                         // 000000002AA0: BE980012
	s_mov_b32 s26, s6                                          // 000000002AA4: BE9A0006
	s_mov_b32 s27, s7                                          // 000000002AA8: BE9B0007
	buffer_load_dwordx4 v[12:15], v43, s[24:27], 0 offen       // 000000002AAC: E05C1000 80060C2B
	buffer_load_dwordx4 v[16:19], v44, s[24:27], 0 offen       // 000000002AB4: E05C1000 8006102C
	buffer_load_dword v34, off, s[4:7], 0                      // 000000002ABC: E0500000 80012200
	s_waitcnt vmcnt(2)                                         // 000000002AC4: BF8C0F72
	ds_write_b128 v42, v[6:9]                                  // 000000002AC8: D9BE0000 0000062A
	s_waitcnt vmcnt(1)                                         // 000000002AD0: BF8C0F71
	ds_write_b128 v42, v[12:15] offset:16384                   // 000000002AD4: D9BE4000 00000C2A
	s_waitcnt vmcnt(0)                                         // 000000002ADC: BF8C0F70
	ds_write_b128 v42, v[16:19] offset:24576                   // 000000002AE0: D9BE6000 0000102A
	s_and_saveexec_b64 s[2:3], vcc                             // 000000002AE8: BE82206A
	s_cmpk_gt_i32 s9, 0x80                                     // 000000002AEC: B2090080
	s_cselect_b32 s10, s8, 0                                   // 000000002AF0: 850A8008
	v_add_lshl_u32 v2, s10, v45, 2                             // 000000002AF4: D1FE0002 020A5A0A
	s_mov_b32 s22, s6                                          // 000000002AFC: BE960006
	s_mov_b32 s23, s7                                          // 000000002B00: BE970007
	buffer_load_dword v2, v2, s[20:23], 0 offen                // 000000002B04: E0501000 80050202
	s_or_b64 exec, exec, s[2:3]                                // 000000002B0C: 87FE027E
	s_waitcnt lgkmcnt(0)                                       // 000000002B10: BF8CC07F
	s_barrier                                                  // 000000002B14: BF8A0000
	s_cmpk_lt_i32 s9, 0x81                                     // 000000002B18: B3090081
	v_mov_b32_e32 v19, 0                                       // 000000002B1C: 7E260280
	s_cbranch_scc1 160                                         // 000000002B20: BF8500A0 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x11a4>
	s_mov_b32 s9, 2                                            // 000000002B24: BE890082
	s_max_i32 s2, s35, 2                                       // 000000002B28: 84028223
	s_lshl_b32 s10, s2, 7                                      // 000000002B2C: 8E0A8702
	s_add_i32 s2, s34, s36                                     // 000000002B30: 81022422
	s_lshl_b32 s3, s8, 1                                       // 000000002B34: 8E038108
	s_add_i32 s2, s2, s3                                       // 000000002B38: 81020302
	v_add_lshl_u32 v3, s2, v38, 2                              // 000000002B3C: D1FE0003 020A4C02
	s_lshl_b32 s11, s8, 2                                      // 000000002B44: 8E0B8208
	v_mov_b32_e32 v18, 0                                       // 000000002B48: 7E240280
	s_movk_i32 s14, 0x80                                       // 000000002B4C: B00E0080
	s_mov_b32 s15, 4                                           // 000000002B50: BE8F0084
	s_movk_i32 s36, 0x800                                      // 000000002B54: B0240800
	v_mov_b32_e32 v5, v34                                      // 000000002B58: 7E0A0322
	v_mov_b32_e32 v19, v18                                     // 000000002B5C: 7E260312
	v_mov_b32_e32 v30, v18                                     // 000000002B60: 7E3C0312
	v_mov_b32_e32 v31, v18                                     // 000000002B64: 7E3E0312
	v_mov_b32_e32 v32, v18                                     // 000000002B68: 7E400312
	v_mov_b32_e32 v33, v18                                     // 000000002B6C: 7E420312
	v_mov_b32_e32 v22, v18                                     // 000000002B70: 7E2C0312
	v_mov_b32_e32 v23, v18                                     // 000000002B74: 7E2E0312
	v_mov_b32_e32 v24, v18                                     // 000000002B78: 7E300312
	v_mov_b32_e32 v25, v18                                     // 000000002B7C: 7E320312
	v_mov_b32_e32 v26, v18                                     // 000000002B80: 7E340312
	v_mov_b32_e32 v27, v18                                     // 000000002B84: 7E360312
	v_mov_b32_e32 v28, v18                                     // 000000002B88: 7E380312
	v_mov_b32_e32 v29, v18                                     // 000000002B8C: 7E3A0312
	v_mov_b32_e32 v20, v18                                     // 000000002B90: 7E280312
	v_mov_b32_e32 v21, v18                                     // 000000002B94: 7E2A0312
	s_cmp_ge_i32 s9, s35                                       // 000000002B98: BF032309
	s_waitcnt vmcnt(0)                                         // 000000002B9C: BF8C0F70
	v_mov_b32_e32 v35, v2                                      // 000000002BA0: 7E460302
	s_cbranch_scc1 7                                           // 000000002BA4: BF850007 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xfc4>
	v_mov_b32_e32 v2, 0                                        // 000000002BA8: 7E040280
	s_and_saveexec_b64 s[2:3], vcc                             // 000000002BAC: BE82206A
	s_mov_b32 s22, s6                                          // 000000002BB0: BE960006
	s_mov_b32 s23, s7                                          // 000000002BB4: BE970007
	buffer_load_dword v2, v3, s[20:23], 0 offen                // 000000002BB8: E0501000 80050203
	s_or_b64 exec, exec, s[2:3]                                // 000000002BC0: 87FE027E
	v_mov_b32_e32 v12, s15                                     // 000000002BC4: 7E18020F
	buffer_load_dword v34, v12, s[4:7], 0 offen                // 000000002BC8: E0501000 8001220C
	buffer_load_dwordx4 v[6:9], v10, s[28:31], s14 offen       // 000000002BD0: E05C1000 0E07060A
	s_mov_b32 s24, s18                                         // 000000002BD8: BE980012
	s_mov_b32 s26, s6                                          // 000000002BDC: BE9A0006
	s_mov_b32 s27, s7                                          // 000000002BE0: BE9B0007
	buffer_load_dwordx4 v[12:15], v43, s[24:27], s36 offen     // 000000002BE4: E05C1000 24060C2B
	ds_read_b128 v[46:49], v11                                 // 000000002BEC: D9FE0000 2E00000B
	ds_read_b128 v[50:53], v36                                 // 000000002BF4: D9FE0000 32000024
	ds_read_b128 v[54:57], v37 offset:16384                    // 000000002BFC: D9FE4000 36000025
	ds_read_b128 v[58:61], v39 offset:16384                    // 000000002C04: D9FE4000 3A000027
	ds_read_b128 v[62:65], v40 offset:16384                    // 000000002C0C: D9FE4000 3E000028
	ds_read_b128 v[66:69], v41 offset:16384                    // 000000002C14: D9FE4000 42000029
	v_mul_f32_e32 v16, v4, v5                                  // 000000002C1C: 0A200B04
	s_waitcnt lgkmcnt(4)                                       // 000000002C20: BF8CC47F
	s_setprio 1                                                // 000000002C24: BF8F0001
	s_waitcnt lgkmcnt(3)                                       // 000000002C28: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[54:55], v[46:47], 0// 000000002C2C: D3F30046 02025D36
	s_waitcnt lgkmcnt(1)                                       // 000000002C34: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[62:63], v[46:47], 0// 000000002C38: D3F3004A 02025D3E
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[56:57], v[48:49], v[70:73]// 000000002C40: D3F30036 051A6138
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[64:65], v[48:49], v[74:77]// 000000002C48: D3F3003E 052A6140
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[58:59], v[50:51], v[54:57]// 000000002C50: D3F30036 04DA653A
	s_waitcnt lgkmcnt(0)                                       // 000000002C58: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[66:67], v[50:51], v[62:65]// 000000002C5C: D3F3003E 04FA6542
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[60:61], v[52:53], v[54:57]// 000000002C64: D3F30036 04DA693C
	s_waitcnt lgkmcnt(1)                                       // 000000002C6C: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[68:69], v[52:53], v[62:65]// 000000002C70: D3F3003A 04FA6944
	s_setprio 0                                                // 000000002C78: BF8F0000
	s_nop 2                                                    // 000000002C7C: BF800002
	buffer_load_dwordx4 v[62:65], v44, s[24:27], s36 offen     // 000000002C80: E05C1000 24063E2C
	ds_read_b128 v[66:69], v37 offset:24576                    // 000000002C88: D9FE6000 42000025
	ds_read_b128 v[70:73], v39 offset:24576                    // 000000002C90: D9FE6000 46000027
	ds_read_b128 v[74:77], v40 offset:24576                    // 000000002C98: D9FE6000 4A000028
	ds_read_b128 v[78:81], v41 offset:24576                    // 000000002CA0: D9FE6000 4E000029
	s_waitcnt vmcnt(2)                                         // 000000002CA8: BF8C0F72
	ds_write_b128 v42, v[6:9]                                  // 000000002CAC: D9BE0000 0000062A
	v_pk_fma_f32 v[30:31], v[54:55], v[16:17], v[30:31] op_sel_hi:[1,0,1]// 000000002CB4: D3B0401E 0C7A2136
	v_pk_fma_f32 v[32:33], v[56:57], v[16:17], v[32:33] op_sel_hi:[1,0,1]// 000000002CBC: D3B04020 0C822138
	v_pk_fma_f32 v[22:23], v[58:59], v[16:17], v[22:23] op_sel_hi:[1,0,1]// 000000002CC4: D3B04016 0C5A213A
	v_pk_fma_f32 v[24:25], v[60:61], v[16:17], v[24:25] op_sel_hi:[1,0,1]// 000000002CCC: D3B04018 0C62213C
	s_waitcnt lgkmcnt(4)                                       // 000000002CD4: BF8CC47F
	s_setprio 1                                                // 000000002CD8: BF8F0001
	v_mfma_f32_16x16x32_fp8_fp8 v[4:7], v[66:67], v[46:47], 0  // 000000002CDC: D3F30004 02025D42
	s_waitcnt lgkmcnt(2)                                       // 000000002CE4: BF8CC27F
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[74:75], v[46:47], 0// 000000002CE8: D3F30036 02025D4A
	v_mfma_f32_16x16x32_fp8_fp8 v[4:7], v[68:69], v[48:49], v[4:7]// 000000002CF0: D3F30004 04126144
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[76:77], v[48:49], v[54:57]// 000000002CF8: D3F3002E 04DA614C
	v_mfma_f32_16x16x32_fp8_fp8 v[4:7], v[70:71], v[50:51], v[4:7]// 000000002D00: D3F30004 04126546
	s_waitcnt lgkmcnt(1)                                       // 000000002D08: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[78:79], v[50:51], v[46:49]// 000000002D0C: D3F3002E 04BA654E
	v_mfma_f32_16x16x32_fp8_fp8 v[4:7], v[72:73], v[52:53], v[4:7]// 000000002D14: D3F30004 04126948
	s_waitcnt lgkmcnt(1)                                       // 000000002D1C: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[80:81], v[52:53], v[46:49]// 000000002D20: D3F3002E 04BA6950
	s_setprio 0                                                // 000000002D28: BF8F0000
	s_waitcnt vmcnt(1)                                         // 000000002D2C: BF8C0F71
	ds_write_b128 v42, v[12:15] offset:16384                   // 000000002D30: D9BE4000 00000C2A
	s_nop 1                                                    // 000000002D38: BF800001
	v_pk_fma_f32 v[26:27], v[4:5], v[16:17], v[26:27] op_sel_hi:[1,0,1]// 000000002D3C: D3B0401A 0C6A2104
	v_pk_fma_f32 v[28:29], v[6:7], v[16:17], v[28:29] op_sel_hi:[1,0,1]// 000000002D44: D3B0401C 0C722106
	v_pk_fma_f32 v[20:21], v[46:47], v[16:17], v[20:21] op_sel_hi:[1,0,1]// 000000002D4C: D3B04014 0C52212E
	v_pk_fma_f32 v[18:19], v[48:49], v[16:17], v[18:19] op_sel_hi:[1,0,1]// 000000002D54: D3B04012 0C4A2130
	s_waitcnt vmcnt(0)                                         // 000000002D5C: BF8C0F70
	ds_write_b128 v42, v[62:65] offset:24576                   // 000000002D60: D9BE6000 00003E2A
	s_waitcnt lgkmcnt(1)                                       // 000000002D68: BF8CC17F
	s_barrier                                                  // 000000002D6C: BF8A0000
	s_addk_i32 s14, 0x80                                       // 000000002D70: B70E0080
	s_add_i32 s15, s15, 4                                      // 000000002D74: 810F840F
	s_addk_i32 s36, 0x800                                      // 000000002D78: B7240800
	s_add_i32 s9, s9, 1                                        // 000000002D7C: 81098109
	s_cmp_eq_u32 s10, s14                                      // 000000002D80: BF060E0A
	v_add_u32_e32 v3, s11, v3                                  // 000000002D84: 6806060B
	s_cbranch_scc1 22                                          // 000000002D88: BF850016 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x11e4>
	v_mov_b32_e32 v5, v34                                      // 000000002D8C: 7E0A0322
	v_mov_b32_e32 v4, v35                                      // 000000002D90: 7E080323
	s_cmp_ge_i32 s9, s35                                       // 000000002D94: BF032309
	v_mov_b32_e32 v35, v2                                      // 000000002D98: 7E460302
	s_cbranch_scc0 65410                                       // 000000002D9C: BF84FF82 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xfa8>
	s_branch 65416                                             // 000000002DA0: BF82FF88 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xfc4>
	v_mov_b32_e32 v18, v19                                     // 000000002DA4: 7E240313
	v_mov_b32_e32 v21, v19                                     // 000000002DA8: 7E2A0313
	v_mov_b32_e32 v20, v19                                     // 000000002DAC: 7E280313
	v_mov_b32_e32 v29, v19                                     // 000000002DB0: 7E3A0313
	v_mov_b32_e32 v28, v19                                     // 000000002DB4: 7E380313
	v_mov_b32_e32 v27, v19                                     // 000000002DB8: 7E360313
	v_mov_b32_e32 v26, v19                                     // 000000002DBC: 7E340313
	v_mov_b32_e32 v25, v19                                     // 000000002DC0: 7E320313
	v_mov_b32_e32 v24, v19                                     // 000000002DC4: 7E300313
	v_mov_b32_e32 v23, v19                                     // 000000002DC8: 7E2E0313
	v_mov_b32_e32 v22, v19                                     // 000000002DCC: 7E2C0313
	v_mov_b32_e32 v33, v19                                     // 000000002DD0: 7E420313
	v_mov_b32_e32 v32, v19                                     // 000000002DD4: 7E400313
	v_mov_b32_e32 v31, v19                                     // 000000002DD8: 7E3E0313
	v_mov_b32_e32 v30, v19                                     // 000000002DDC: 7E3C0313
	v_mov_b32_e32 v35, v4                                      // 000000002DE0: 7E460304
	ds_read_b128 v[6:9], v11                                   // 000000002DE4: D9FE0000 0600000B
	ds_read_b128 v[42:45], v36                                 // 000000002DEC: D9FE0000 2A000024
	s_waitcnt vmcnt(0)                                         // 000000002DF4: BF8C0F70
	ds_read_b128 v[2:5], v37 offset:16384                      // 000000002DF8: D9FE4000 02000025
	ds_read_b128 v[14:17], v37 offset:24576                    // 000000002E00: D9FE6000 0E000025
	ds_read_b128 v[10:13], v39 offset:16384                    // 000000002E08: D9FE4000 0A000027
	ds_read_b128 v[46:49], v39 offset:24576                    // 000000002E10: D9FE6000 2E000027
	ds_read_b128 v[50:53], v40 offset:16384                    // 000000002E18: D9FE4000 32000028
	ds_read_b128 v[54:57], v40 offset:24576                    // 000000002E20: D9FE6000 36000028
	ds_read_b128 v[58:61], v41 offset:16384                    // 000000002E28: D9FE4000 3A000029
	ds_read_b128 v[62:65], v41 offset:24576                    // 000000002E30: D9FE6000 3E000029
	s_waitcnt lgkmcnt(4)                                       // 000000002E38: BF8CC47F
	s_setprio 1                                                // 000000002E3C: BF8F0001
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[2:3], v[6:7], 0    // 000000002E40: D3F30042 02020D02
	s_waitcnt lgkmcnt(3)                                       // 000000002E48: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[50:51], v[6:7], 0  // 000000002E4C: D3F30046 02020D32
	v_mfma_f32_16x16x32_fp8_fp8 v[2:5], v[4:5], v[8:9], v[66:69]// 000000002E54: D3F30002 050A1104
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[52:53], v[8:9], v[70:73]// 000000002E5C: D3F30032 051A1134
	v_mfma_f32_16x16x32_fp8_fp8 v[2:5], v[10:11], v[42:43], v[2:5]// 000000002E64: D3F30002 040A550A
	s_waitcnt lgkmcnt(1)                                       // 000000002E6C: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[58:59], v[42:43], v[50:53]// 000000002E70: D3F30032 04CA553A
	v_mfma_f32_16x16x32_fp8_fp8 v[10:13], v[12:13], v[44:45], v[2:5]// 000000002E78: D3F3000A 040A590C
	s_waitcnt lgkmcnt(1)                                       // 000000002E80: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[2:5], v[60:61], v[44:45], v[50:53]// 000000002E84: D3F30002 04CA593C
	s_setprio 0                                                // 000000002E8C: BF8F0000
	s_setprio 1                                                // 000000002E90: BF8F0001
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[14:15], v[6:7], 0  // 000000002E94: D3F30032 02020D0E
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[54:55], v[6:7], 0  // 000000002E9C: D3F3003A 02020D36
	v_mfma_f32_16x16x32_fp8_fp8 v[14:17], v[16:17], v[8:9], v[50:53]// 000000002EA4: D3F3000E 04CA1110
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[56:57], v[8:9], v[58:61]// 000000002EAC: D3F30006 04EA1138
	v_mfma_f32_16x16x32_fp8_fp8 v[14:17], v[46:47], v[42:43], v[14:17]// 000000002EB4: D3F3000E 043A552E
	s_waitcnt lgkmcnt(0)                                       // 000000002EBC: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[62:63], v[42:43], v[6:9]// 000000002EC0: D3F30006 041A553E
	v_mfma_f32_16x16x32_fp8_fp8 v[14:17], v[48:49], v[44:45], v[14:17]// 000000002EC8: D3F3000E 043A5930
	s_waitcnt lgkmcnt(1)                                       // 000000002ED0: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[64:65], v[44:45], v[6:9]// 000000002ED4: D3F30006 041A5940
	s_setprio 0                                                // 000000002EDC: BF8F0000
	s_barrier                                                  // 000000002EE0: BF8A0000
	s_lshl_b32 s2, s19, 4                                      // 000000002EE4: 8E028413
	v_and_b32_e32 v1, 12, v1                                   // 000000002EE8: 2602028C
	s_movk_i32 s3, 0x48                                        // 000000002EEC: B0030048
	v_mad_u32_u24 v1, v38, s3, v1                              // 000000002EF0: D1C30001 04040726
	s_add_i32 s17, s17, s2                                     // 000000002EF8: 81110211
	v_add_lshl_u32 v38, s17, v1, 1                             // 000000002EFC: D1FE0026 02060211
	v_lshrrev_b32_e32 v1, 3, v0                                // 000000002F04: 20020083
	v_or_b32_e32 v37, s34, v1                                  // 000000002F08: 284A0222
	v_lshlrev_b32_e32 v0, 3, v0                                // 000000002F0C: 24000083
	v_and_b32_e32 v0, 56, v0                                   // 000000002F10: 260000B8
	v_mul_u32_u24_e32 v36, 0x48, v1                            // 000000002F14: 104802FF 00000048
	s_cmp_le_i32 s8, s34                                       // 000000002F1C: BF052208
	v_add_lshl_u32 v36, v36, v0, 1                             // 000000002F20: D1FE0024 02060124
	s_cbranch_scc1 66                                          // 000000002F28: BF850042 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x1434>
	v_mul_f32_e32 v34, v35, v34                                // 000000002F2C: 0A444523
	v_pk_fma_f32 v[12:13], v[12:13], v[34:35], v[32:33] op_sel_hi:[1,0,1]// 000000002F30: D3B0400C 0C82450C
	v_pk_fma_f32 v[10:11], v[10:11], v[34:35], v[30:31] op_sel_hi:[1,0,1]// 000000002F38: D3B0400A 0C7A450A
	v_pk_fma_f32 v[16:17], v[16:17], v[34:35], v[28:29] op_sel_hi:[1,0,1]// 000000002F40: D3B04010 0C724510
	v_pk_fma_f32 v[14:15], v[14:15], v[34:35], v[26:27] op_sel_hi:[1,0,1]// 000000002F48: D3B0400E 0C6A450E
	s_mov_b32 s2, 0x7060302                                    // 000000002F50: BE8200FF 07060302
	v_perm_b32 v13, v13, v12, s2                               // 000000002F58: D1ED000D 000A190D
	v_perm_b32 v12, v11, v10, s2                               // 000000002F60: D1ED000C 000A150B
	v_perm_b32 v11, v17, v16, s2                               // 000000002F68: D1ED000B 000A2111
	v_perm_b32 v10, v15, v14, s2                               // 000000002F70: D1ED000A 000A1D0F
	v_pk_fma_f32 v[4:5], v[4:5], v[34:35], v[24:25] op_sel_hi:[1,0,1]// 000000002F78: D3B04004 0C624504
	v_pk_fma_f32 v[2:3], v[2:3], v[34:35], v[22:23] op_sel_hi:[1,0,1]// 000000002F80: D3B04002 0C5A4502
	v_pk_fma_f32 v[8:9], v[8:9], v[34:35], v[18:19] op_sel_hi:[1,0,1]// 000000002F88: D3B04008 0C4A4508
	v_pk_fma_f32 v[6:7], v[6:7], v[34:35], v[20:21] op_sel_hi:[1,0,1]// 000000002F90: D3B04006 0C524506
	v_perm_b32 v5, v5, v4, s2                                  // 000000002F98: D1ED0005 000A0905
	v_perm_b32 v4, v3, v2, s2                                  // 000000002FA0: D1ED0004 000A0503
	ds_write2_b64 v38, v[12:13], v[4:5] offset1:8              // 000000002FA8: D89C0800 00040C26
	v_perm_b32 v3, v9, v8, s2                                  // 000000002FB0: D1ED0003 000A1109
	v_perm_b32 v2, v7, v6, s2                                  // 000000002FB8: D1ED0002 000A0D07
	v_add_u32_e32 v4, 0x4000, v38                              // 000000002FC0: 68084CFF 00004000
	ds_write2_b64 v4, v[10:11], v[2:3] offset1:8               // 000000002FC8: D89C0800 00020A04
	s_waitcnt lgkmcnt(0)                                       // 000000002FD0: BF8CC07F
	s_barrier                                                  // 000000002FD4: BF8A0000
	v_cmp_gt_i32_e32 vcc, s8, v37                              // 000000002FD8: 7D884A08
	s_and_saveexec_b64 s[2:3], vcc                             // 000000002FDC: BE82206A
	s_cbranch_execz 17                                         // 000000002FE0: BF880011 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x1428>
	v_mul_lo_u32 v6, s33, v1                                   // 000000002FE4: D2850006 00020221
	ds_read_b128 v[2:5], v36                                   // 000000002FEC: D9FE0000 02000024
	v_add_lshl_u32 v10, v6, v0, 1                              // 000000002FF4: D1FE000A 02060106
	ds_read_b128 v[6:9], v36 offset:16384                      // 000000002FFC: D9FE4000 06000024
	s_mov_b32 s14, s6                                          // 000000003004: BE8E0006
	s_mov_b32 s15, s7                                          // 000000003008: BE8F0007
	s_waitcnt lgkmcnt(1)                                       // 00000000300C: BF8CC17F
	buffer_store_dwordx4 v[2:5], v10, s[12:15], 0 offen sc0 nt // 000000003010: E07E5000 8003020A
	s_movk_i32 s4, 0x80                                        // 000000003018: B0040080
	s_waitcnt lgkmcnt(0)                                       // 00000000301C: BF8CC07F
	buffer_store_dwordx4 v[6:9], v10, s[12:15], s4 offen sc0 nt// 000000003020: E07E5000 0403060A
	s_or_b64 exec, exec, s[2:3]                                // 000000003028: 87FE027E
	s_waitcnt lgkmcnt(0)                                       // 00000000302C: BF8CC07F
	s_barrier                                                  // 000000003030: BF8A0000
	s_cmp_ge_i32 s16, s8                                       // 000000003034: BF030810
	s_cbranch_scc1 37                                          // 000000003038: BF850025 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x14d0>
	s_mov_b32 s0, 0x7060302                                    // 00000000303C: BE8000FF 07060302
	v_perm_b32 v2, 0, 0, s0                                    // 000000003044: D1ED0002 00010080
	v_mov_b32_e32 v3, v2                                       // 00000000304C: 7E060302
	ds_write2_b64 v38, v[2:3], v[2:3] offset1:8                // 000000003050: D89C0800 00020226
	v_add_u32_e32 v4, 0x4000, v38                              // 000000003058: 68084CFF 00004000
	ds_write2_b64 v4, v[2:3], v[2:3] offset1:8                 // 000000003060: D89C0800 00020204
	s_waitcnt lgkmcnt(0)                                       // 000000003068: BF8CC07F
	s_barrier                                                  // 00000000306C: BF8A0000
	v_add_u32_e32 v2, 64, v37                                  // 000000003070: 68044AC0
	v_cmp_gt_i32_e32 vcc, s8, v2                               // 000000003074: 7D880408
	s_and_saveexec_b64 s[0:1], vcc                             // 000000003078: BE80206A
	s_cbranch_execz 18                                         // 00000000307C: BF880012 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x14c8>
	v_mul_lo_u32 v1, s33, v1                                   // 000000003080: D2850001 00020221
	ds_read_b128 v[2:5], v36                                   // 000000003088: D9FE0000 02000024
	ds_read_b128 v[6:9], v36 offset:16384                      // 000000003090: D9FE4000 06000024
	s_lshl_b32 s2, s33, 7                                      // 000000003098: 8E028721
	v_add_lshl_u32 v0, v1, v0, 1                               // 00000000309C: D1FE0000 02060101
	s_mov_b32 s14, s6                                          // 0000000030A4: BE8E0006
	s_mov_b32 s15, s7                                          // 0000000030A8: BE8F0007
	s_waitcnt lgkmcnt(1)                                       // 0000000030AC: BF8CC17F
	buffer_store_dwordx4 v[2:5], v0, s[12:15], s2 offen sc0 nt // 0000000030B0: E07E5000 02030200
	s_addk_i32 s2, 0x80                                        // 0000000030B8: B7020080
	s_waitcnt lgkmcnt(0)                                       // 0000000030BC: BF8CC07F
	buffer_store_dwordx4 v[6:9], v0, s[12:15], s2 offen sc0 nt // 0000000030C0: E07E5000 02030600
	s_or_b64 exec, exec, s[0:1]                                // 0000000030C8: 87FE007E
	s_mov_b64 s[0:1], -1                                       // 0000000030CC: BE8001C1
	s_and_b64 vcc, exec, s[0:1]                                // 0000000030D0: 86EA007E
	s_cbranch_vccz 1                                           // 0000000030D4: BF860001 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x14dc>
	s_waitcnt lgkmcnt(0)                                       // 0000000030D8: BF8CC07F
	s_endpgm                                                   // 0000000030DC: BF810000
	s_mov_b64 s[0:1], 0                                        // 0000000030E0: BE800180
	s_mov_b64 vcc, exec                                        // 0000000030E4: BEEA017E
	s_cbranch_execnz 65122                                     // 0000000030E8: BF89FE62 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xe74>
	s_branch 65528                                             // 0000000030EC: BF82FFF8 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0x14d0>
	s_mov_b64 s[0:1], 0                                        // 0000000030F0: BE800180
	s_mov_b64 vcc, 0                                           // 0000000030F4: BEEA0180
	s_branch 65011                                             // 0000000030F8: BF82FDF3 <_Z56gemm_a8w8_blockscale_bpreshuffle_singlebuf_kernel_gfx942I51opus_gemm_a8w8_blockscale_bpreshuffle_traits_gfx942ILi512EN4opus3seqIJLi128ELi128ELi128EEEENS1_5tupleIJDB8_S5_DF16bffEEENS2_IJLi16ELi16ELi4EEEENS2_IJLi1ELi128ELi128EEEENS2_IJLi4ELi2ELi1EEEENS2_IJLi16ELi16ELi32EEEEEEv50opus_gemm_a8w8_blockscale_bpreshuffle_kargs_gfx942+0xcc8>
