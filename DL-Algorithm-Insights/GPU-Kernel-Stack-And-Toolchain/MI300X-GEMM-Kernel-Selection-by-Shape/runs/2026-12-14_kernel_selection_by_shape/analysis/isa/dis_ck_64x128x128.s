
analysis/isa/module_gemm_a8w8_blockscale_bpreshuffle_16.hsaco:	file format elf64-amdgpu

Disassembly of section .text:

0000000000015200 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE>:
	s_load_dwordx4 s[8:11], s[0:1], 0x10                       // 000000015200: C00A0200 00000010
	s_load_dword s20, s[0:1], 0x40                             // 000000015208: C0020500 00000040
	s_load_dwordx2 s[16:17], s[0:1], 0x80                      // 000000015210: C0060400 00000080
	s_load_dwordx4 s[12:15], s[0:1], 0x58                      // 000000015218: C00A0300 00000058
	s_load_dwordx4 s[4:7], s[0:1], 0x70                        // 000000015220: C00A0100 00000070
	s_getpc_b64 s[18:19]                                       // 000000015228: BE921C00
	s_add_u32 s18, s18, 0xffff85d8                             // 00000001522C: 8012FF12 FFFF85D8
	s_addc_u32 s19, s19, -1                                    // 000000015234: 8213FF13 FFFFFFFF
	s_load_dword s19, s[18:19], 0x0                            // 00000001523C: C00204C9 00000000
	s_waitcnt lgkmcnt(0)                                       // 000000015244: BF8CC07F
	s_add_i32 s3, s9, 0x7f                                     // 000000015248: 8103FF09 0000007F
	s_ashr_i32 s18, s3, 31                                     // 000000015250: 90129F03
	s_lshr_b32 s18, s18, 25                                    // 000000015254: 8F129912
	s_add_i32 s3, s3, s18                                      // 000000015258: 81031203
	s_ashr_i32 s18, s3, 7                                      // 00000001525C: 90128703
	s_add_i32 s33, s8, -1                                      // 000000015260: 8121C108
	s_cmp_lt_u32 s33, 64                                       // 000000015264: BF0AC021
	s_mov_b32 s34, 0                                           // 000000015268: BEA20080
	s_cbranch_scc1 30                                          // 00000001526C: BF85001E <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xe8>
	s_add_i32 s3, s9, -1                                       // 000000015270: 8103C109
	s_cmpk_lt_u32 s3, 0x80                                     // 000000015274: B6030080
	s_mov_b32 s21, 0                                           // 000000015278: BE950080
	s_cbranch_scc1 107                                         // 00000001527C: BF85006B <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x22c>
	s_add_i32 s3, s8, 63                                       // 000000015280: 8103BF08
	s_ashr_i32 s21, s3, 31                                     // 000000015284: 90159F03
	s_lshr_b32 s21, s21, 26                                    // 000000015288: 8F159A15
	s_add_i32 s3, s3, s21                                      // 00000001528C: 81031503
	s_ashr_i32 s21, s3, 6                                      // 000000015290: 90158603
	s_mul_i32 s3, s18, s21                                     // 000000015294: 92031512
	s_add_i32 s23, s3, 7                                       // 000000015298: 81178703
	s_ashr_i32 s22, s23, 31                                    // 00000001529C: 90169F17
	s_lshr_b32 s22, s22, 29                                    // 0000000152A0: 8F169D16
	s_add_i32 s23, s23, s22                                    // 0000000152A4: 81171617
	s_ashr_i32 s22, s23, 3                                     // 0000000152A8: 90168317
	s_and_b32 s23, s23, -8                                     // 0000000152AC: 8617C817
	s_sub_i32 s23, s3, s23                                     // 0000000152B0: 81971703
	s_add_i32 s23, s23, 8                                      // 0000000152B4: 81178817
	s_ashr_i32 s3, s2, 31                                      // 0000000152B8: 90039F02
	s_lshr_b32 s3, s3, 29                                      // 0000000152BC: 8F039D03
	s_add_i32 s26, s2, s3                                      // 0000000152C0: 811A0302
	s_and_b32 s3, s26, -8                                      // 0000000152C4: 8603C81A
	s_sub_i32 s25, s2, s3                                      // 0000000152C8: 81990302
	s_cmp_gt_i32 s25, s23                                      // 0000000152CC: BF021719
	s_cbranch_scc1 7                                           // 0000000152D0: BF850007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xf0>
	s_mul_i32 s24, s22, s25                                    // 0000000152D4: 92181916
	s_mov_b64 vcc, exec                                        // 0000000152D8: BEEA017E
	s_ashr_i32 s2, s26, 3                                      // 0000000152DC: 9002831A
	s_cbranch_execz 5                                          // 0000000152E0: BF880005 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xf8>
	s_branch 7                                                 // 0000000152E4: BF820007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x104>
	s_mov_b32 s3, 0                                            // 0000000152E8: BE830080
	s_branch 81                                                // 0000000152EC: BF820051 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x234>
	s_mov_b64 vcc, 0                                           // 0000000152F0: BEEA0180
	s_ashr_i32 s2, s26, 3                                      // 0000000152F4: 9002831A
	s_add_i32 s3, s22, -1                                      // 0000000152F8: 8103C116
	s_mul_i32 s3, s3, s25                                      // 0000000152FC: 92031903
	s_add_i32 s24, s23, s3                                     // 000000015300: 81180317
	s_abs_i32 s25, s18                                         // 000000015304: BE993012
	v_cvt_f32_u32_e32 v1, s25                                  // 000000015308: 7E020C19
	v_rcp_iflag_f32_e32 v1, v1                                 // 00000001530C: 7E024701
	s_add_i32 s22, s24, s2                                     // 000000015310: 81160218
	s_xor_b32 s2, s22, s18                                     // 000000015314: 88021216
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 000000015318: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 000000015320: 7E020F01
	s_abs_i32 s23, s22                                         // 000000015324: BE973016
	s_sub_i32 s24, 0, s25                                      // 000000015328: 81981980
	s_ashr_i32 s3, s2, 31                                      // 00000001532C: 90039F02
	v_readfirstlane_b32 s2, v1                                 // 000000015330: 7E040501
	s_mul_i32 s24, s24, s2                                     // 000000015334: 92180218
	s_mul_hi_u32 s24, s2, s24                                  // 000000015338: 96181802
	s_add_i32 s2, s2, s24                                      // 00000001533C: 81021802
	s_mul_hi_u32 s2, s23, s2                                   // 000000015340: 96020217
	s_mul_i32 s24, s2, s25                                     // 000000015344: 92181902
	s_add_i32 s26, s2, 1                                       // 000000015348: 811A8102
	s_sub_i32 s23, s23, s24                                    // 00000001534C: 81971817
	s_sub_i32 s24, s23, s25                                    // 000000015350: 81981917
	s_cmp_ge_u32 s23, s25                                      // 000000015354: BF091917
	s_cselect_b32 s2, s26, s2                                  // 000000015358: 8502021A
	s_cselect_b32 s24, s24, s23                                // 00000001535C: 85181718
	s_add_i32 s23, s2, 1                                       // 000000015360: 81178102
	s_cmp_ge_u32 s24, s25                                      // 000000015364: BF091918
	s_cselect_b32 s23, s23, s2                                 // 000000015368: 85170217
	s_lshr_b32 s2, s21, 30                                     // 00000001536C: 8F029E15
	s_xor_b32 s23, s23, s3                                     // 000000015370: 88170317
	s_add_i32 s2, s21, s2                                      // 000000015374: 81020215
	s_sub_i32 s3, s23, s3                                      // 000000015378: 81830317
	s_mul_i32 s23, s3, s18                                     // 00000001537C: 92171203
	s_sub_i32 s22, s22, s23                                    // 000000015380: 81961716
	s_and_b32 s23, s2, -4                                      // 000000015384: 8617C402
	s_sub_i32 s2, s21, s23                                     // 000000015388: 81821715
	s_cmp_ge_i32 s3, s23                                       // 00000001538C: BF031703
	s_cselect_b32 s23, s2, 4                                   // 000000015390: 85178402
	s_ashr_i32 s2, s3, 31                                      // 000000015394: 90029F03
	s_lshr_b32 s2, s2, 30                                      // 000000015398: 8F029E02
	s_abs_i32 s26, s23                                         // 00000001539C: BE9A3017
	v_cvt_f32_u32_e32 v1, s26                                  // 0000000153A0: 7E020C1A
	s_add_i32 s2, s3, s2                                       // 0000000153A4: 81020203
	s_and_b32 s2, s2, -4                                       // 0000000153A8: 8602C402
	s_sub_i32 s2, s3, s2                                       // 0000000153AC: 81820203
	v_rcp_iflag_f32_e32 v1, v1                                 // 0000000153B0: 7E024701
	s_mul_i32 s21, s2, s18                                     // 0000000153B4: 92151202
	s_add_i32 s22, s21, s22                                    // 0000000153B8: 81161615
	s_xor_b32 s21, s22, s23                                    // 0000000153BC: 88151716
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 0000000153C0: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 0000000153C8: 7E020F01
	s_ashr_i32 s21, s21, 31                                    // 0000000153CC: 90159F15
	s_abs_i32 s25, s22                                         // 0000000153D0: BE993016
	s_sub_i32 s27, 0, s26                                      // 0000000153D4: 819B1A80
	v_readfirstlane_b32 s24, v1                                // 0000000153D8: 7E300501
	s_mul_i32 s27, s27, s24                                    // 0000000153DC: 921B181B
	s_mul_hi_u32 s27, s24, s27                                 // 0000000153E0: 961B1B18
	s_add_i32 s24, s24, s27                                    // 0000000153E4: 81181B18
	s_mul_hi_u32 s24, s25, s24                                 // 0000000153E8: 96181819
	s_mul_i32 s27, s24, s26                                    // 0000000153EC: 921B1A18
	s_sub_i32 s25, s25, s27                                    // 0000000153F0: 81991B19
	s_add_i32 s28, s24, 1                                      // 0000000153F4: 811C8118
	s_sub_i32 s27, s25, s26                                    // 0000000153F8: 819B1A19
	s_cmp_ge_u32 s25, s26                                      // 0000000153FC: BF091A19
	s_cselect_b32 s24, s28, s24                                // 000000015400: 8518181C
	s_cselect_b32 s27, s27, s25                                // 000000015404: 851B191B
	s_add_i32 s25, s24, 1                                      // 000000015408: 81198118
	s_cmp_ge_u32 s27, s26                                      // 00000001540C: BF091A1B
	s_cselect_b32 s24, s25, s24                                // 000000015410: 85181819
	s_xor_b32 s24, s24, s21                                    // 000000015414: 88181518
	s_sub_i32 s21, s24, s21                                    // 000000015418: 81951518
	s_mul_i32 s23, s21, s23                                    // 00000001541C: 92171715
	s_sub_i32 s22, s22, s23                                    // 000000015420: 81961716
	s_add_i32 s3, s22, s3                                      // 000000015424: 81030316
	s_sub_i32 s2, s3, s2                                       // 000000015428: 81820203
	s_mov_b32 s3, s2                                           // 00000001542C: BE830002
	s_mov_b32 s2, s21                                          // 000000015430: BE820015
	s_add_i32 s22, s9, 15                                      // 000000015434: 81168F09
	s_add_i32 s21, s10, 63                                     // 000000015438: 8115BF0A
	s_ashr_i32 s23, s21, 31                                    // 00000001543C: 90179F15
	s_lshr_b32 s23, s23, 26                                    // 000000015440: 8F179A17
	s_add_i32 s21, s21, s23                                    // 000000015444: 81151715
	s_ashr_i32 s21, s21, 6                                     // 000000015448: 90158615
	s_ashr_i32 s23, s22, 31                                    // 00000001544C: 90179F16
	s_lshr_b32 s23, s23, 26                                    // 000000015450: 8F179A17
	s_add_i32 s22, s22, s23                                    // 000000015454: 81161716
	s_ashr_i32 s22, s22, 6                                     // 000000015458: 90168616
	s_lshl_b32 s35, s21, 12                                    // 00000001545C: 8E238C15
	s_lshl_b32 s26, s21, 10                                    // 000000015460: 8E1A8A15
	s_add_i32 s22, s22, -1                                     // 000000015464: 8116C116
	s_mul_i32 s22, s35, s22                                    // 000000015468: 92161623
	s_add_i32 s19, s19, -1                                     // 00000001546C: 8113C113
	s_mul_i32 s19, s19, s26                                    // 000000015470: 92131A13
	s_add_i32 s22, s26, s22                                    // 000000015474: 8116161A
	s_add_i32 s22, s22, s19                                    // 000000015478: 81161316
	s_add_i32 s19, s10, 0x7f                                   // 00000001547C: 8113FF0A 0000007F
	s_ashr_i32 s23, s19, 31                                    // 000000015484: 90179F13
	s_lshr_b32 s23, s23, 25                                    // 000000015488: 8F179917
	s_add_i32 s19, s19, s23                                    // 00000001548C: 81131713
	s_ashr_i32 s23, s19, 7                                     // 000000015490: 90178713
	s_add_i32 s24, s23, -1                                     // 000000015494: 8118C117
	s_mul_i32 s19, s24, s8                                     // 000000015498: 92130818
	s_add_i32 s19, s33, s19                                    // 00000001549C: 81131321
	s_lshl_b32 s19, s19, 2                                     // 0000000154A0: 8E138213
	s_add_i32 s18, s18, -1                                     // 0000000154A4: 8112C112
	s_mul_i32 s18, s18, s23                                    // 0000000154A8: 92121712
	s_add_i32 s18, s24, s18                                    // 0000000154AC: 81121218
	s_lshl_b32 s18, s18, 2                                     // 0000000154B0: 8E128212
	s_lshl_b32 s24, s3, 6                                      // 0000000154B4: 8E188603
	v_and_b32_e32 v101, 7, v0                                  // 0000000154B8: 26CA0087
	v_lshrrev_b32_e32 v1, 2, v0                                // 0000000154BC: 20020082
	v_and_b32_e32 v17, 62, v1                                  // 0000000154C0: 262202BE
	v_add_u32_e32 v2, s24, v17                                 // 0000000154C4: 68042218
	v_lshlrev_b32_e32 v103, 4, v101                            // 0000000154C8: 24CECA84
	v_mul_lo_u32 v104, v2, s11                                 // 0000000154CC: D2850068 00001702
	v_add_u32_e32 v22, v104, v103                              // 0000000154D4: 682CCF68
	v_lshrrev_b32_e32 v16, 6, v0                               // 0000000154D8: 20200086
	v_lshlrev_b32_e32 v2, 4, v0                                // 0000000154DC: 24040084
	v_and_b32_e32 v96, 0x3f0, v2                               // 0000000154E0: 26C004FF 000003F0
	s_mul_i32 s25, s21, s2                                     // 0000000154E8: 92190215
	v_mul_lo_u32 v2, s26, v16                                  // 0000000154EC: D2850002 0002201A
	v_or_b32_e32 v2, v2, v96                                   // 0000000154F4: 2804C102
	v_lshl_add_u32 v10, s25, 13, v2                            // 0000000154F8: D1FD000A 04091A19
	v_and_b32_e32 v11, 15, v0                                  // 000000015500: 2616008F
	v_or_b32_e32 v21, s24, v11                                 // 000000015504: 282A1618
	s_mul_i32 s23, s2, s23                                     // 000000015508: 92171702
	s_mul_i32 s24, s11, s33                                    // 00000001550C: 9218210B
	s_add_i32 s26, s24, s10                                    // 000000015510: 811A0A18
	s_and_b32 s25, s13, 0xffff                                 // 000000015514: 8619FF0D 0000FFFF
	s_mov_b32 s27, 0x20000                                     // 00000001551C: BE9B00FF 00020000
	s_mov_b32 s24, s12                                         // 000000015524: BE98000C
	v_add_u32_e32 v23, s11, v22                                // 000000015528: 682E2C0B
	buffer_load_dwordx4 v[6:9], v22, s[24:27], 0 offen         // 00000001552C: E05C1000 80060616
	buffer_load_dwordx4 v[2:5], v23, s[24:27], 0 offen         // 000000015534: E05C1000 80060217
	s_and_b32 s29, s15, 0xffff                                 // 00000001553C: 861DFF0F 0000FFFF
	s_mov_b32 s28, s14                                         // 000000015544: BE9C000E
	s_mov_b32 s30, s22                                         // 000000015548: BE9E0016
	s_mov_b32 s31, s27                                         // 00000001554C: BE9F001B
	v_add_u32_e32 v12, s35, v10                                // 000000015550: 68181423
	buffer_load_dwordx4 v[42:45], v12, s[28:31], 0 offen       // 000000015554: E05C1000 80072A0C
	buffer_load_dwordx4 v[34:37], v12, s[28:31], 0 offen offset:1024// 00000001555C: E05C1400 8007220C
	buffer_load_dwordx4 v[46:49], v10, s[28:31], 0 offen       // 000000015564: E05C1000 80072E0A
	buffer_load_dwordx4 v[38:41], v10, s[28:31], 0 offen offset:1024// 00000001556C: E05C1400 8007260A
	s_add_i32 s30, s19, 4                                      // 000000015574: 811E8413
	s_and_b32 s37, s7, 0xffff                                  // 000000015578: 8625FF07 0000FFFF
	s_mov_b32 s36, s6                                          // 000000015580: BEA40006
	s_mov_b32 s38, s30                                         // 000000015584: BEA6001E
	s_mov_b32 s39, s27                                         // 000000015588: BEA7001B
	v_lshlrev_b32_e32 v10, 2, v21                              // 00000001558C: 24142A82
	buffer_load_dword v15, v10, s[36:39], 0 offen              // 000000015590: E0501000 80090F0A
	buffer_load_dword v14, v10, s[36:39], 0 offen offset:64    // 000000015598: E0501040 80090E0A
	buffer_load_dword v12, v10, s[36:39], 0 offen offset:128   // 0000000155A0: E0501080 80090C0A
	buffer_load_dword v13, v10, s[36:39], 0 offen offset:192   // 0000000155A8: E05010C0 80090D0A
	s_add_i32 s41, s18, 4                                      // 0000000155B0: 81298412
	s_and_b32 s17, s17, 0xffff                                 // 0000000155B4: 8611FF11 0000FFFF
	s_mov_b32 s18, s41                                         // 0000000155BC: BE920029
	s_mov_b32 s19, s27                                         // 0000000155C0: BE93001B
	s_lshl_b32 s15, s23, 2                                     // 0000000155C4: 8E0F8217
	v_mov_b32_e32 v20, s15                                     // 0000000155C8: 7E28020F
	buffer_load_dword v10, v20, s[16:19], 0 offen              // 0000000155CC: E0501000 80040A14
	s_load_dword s10, s[0:1], 0x28                             // 0000000155D4: C0020280 00000028
	v_and_b32_e32 v25, 6, v1                                   // 0000000155DC: 26320286
	v_xor_b32_e32 v105, v25, v101                              // 0000000155E0: 2AD2CB19
	v_lshlrev_b32_e32 v18, 7, v17                              // 0000000155E4: 24242287
	v_lshl_or_b32 v24, v105, 4, v18                            // 0000000155E8: D2000018 04490969
	v_lshlrev_b32_e32 v26, 7, v11                              // 0000000155F0: 24341687
	v_bfe_u32 v19, v0, 4, 2                                    // 0000000155F4: D1C80013 02090900
	v_xor_b32_e32 v18, v19, v101                               // 0000000155FC: 2A24CB13
	v_lshl_or_b32 v94, v18, 4, v26                             // 000000015600: D200005E 04690912
	s_ashr_i32 s0, s20, 31                                     // 000000015608: 90009F14
	s_lshr_b32 s0, s0, 29                                      // 00000001560C: 8F009D00
	s_add_i32 s20, s20, s0                                     // 000000015610: 81140014
	s_ashr_i32 s7, s20, 3                                      // 000000015614: 90078314
	s_mov_b32 s23, s27                                         // 000000015618: BE97001B
	s_mov_b32 s0, s29                                          // 00000001561C: BE80001D
	s_mov_b32 s29, s37                                         // 000000015620: BE9D0025
	s_waitcnt vmcnt(0)                                         // 000000015624: BF8C0F70
	v_pk_mul_f32 v[92:93], v[10:11], v[14:15] op_sel_hi:[0,1]  // 000000015628: D3B1405C 10021D0A
	v_pk_mul_f32 v[90:91], v[10:11], v[12:13] op_sel_hi:[0,1]  // 000000015630: D3B1405A 1002190A
	ds_write_b128 v24, v[6:9]                                  // 000000015638: D9BE0000 00000618
	v_or_b32_e32 v6, 1, v25                                    // 000000015640: 280C3281
	v_xor_b32_e32 v7, v6, v101                                 // 000000015644: 2A0ECB06
	v_sub_u32_e32 v6, v7, v105                                 // 000000015648: 6A0CD307
	v_lshl_add_u32 v6, v6, 4, v24                              // 00000001564C: D1FD0006 04610906
	v_sub_u32_e32 v7, v105, v7                                 // 000000015654: 6A0E0F69
	v_lshl_add_u32 v116, v7, 4, v6                             // 000000015658: D1FD0074 04190907
	ds_write_b128 v6, v[2:5] offset:128                        // 000000015660: D9BE0080 00000206
	v_add_u32_e32 v2, 0x80, v23                                // 000000015668: 68042EFF 00000080
	buffer_load_dwordx4 v[54:57], v22, s[24:27], 0 offen offset:128// 000000015670: E05C1080 80063616
	buffer_load_dwordx4 v[50:53], v2, s[24:27], 0 offen        // 000000015678: E05C1000 80063202
	v_add_lshl_u32 v2, v21, s8, 2                              // 000000015680: D1FE0002 02081115
	buffer_load_dword v102, v2, s[36:39], 0 offen              // 000000015688: E0501000 80096602
	buffer_load_dword v100, v2, s[36:39], 0 offen offset:64    // 000000015690: E0501040 80096402
	buffer_load_dword v99, v2, s[36:39], 0 offen offset:128    // 000000015698: E0501080 80096302
	buffer_load_dword v97, v2, s[36:39], 0 offen offset:192    // 0000000156A0: E05010C0 80096102
	buffer_load_dword v98, v20, s[16:19], 0 offen offset:4     // 0000000156A8: E0501004 80046214
	s_movk_i32 s1, 0x80                                        // 0000000156B0: B0010080
	s_waitcnt lgkmcnt(0)                                       // 0000000156B4: BF8CC07F
	s_barrier                                                  // 0000000156B8: BF8A0000
	v_or_b32_e32 v2, 4, v19                                    // 0000000156BC: 28042684
	v_xor_b32_e32 v2, v2, v101                                 // 0000000156C0: 2A04CB02
	v_sub_u32_e32 v2, v2, v18                                  // 0000000156C4: 6A042502
	v_lshlrev_b32_e32 v2, 4, v2                                // 0000000156C8: 24040484
	v_add_u32_e32 v95, v94, v2                                 // 0000000156CC: 68BE055E
	s_add_i32 s7, s7, -2                                       // 0000000156D0: 8107C207
	v_or_b32_e32 v108, 1, v1                                   // 0000000156D4: 28D80281
	v_sub_u32_e32 v2, v108, v17                                // 0000000156D8: 6A04236C
	v_lshlrev_b32_e32 v109, 7, v2                              // 0000000156DC: 24DA0487
	v_lshlrev_b32_e32 v3, 10, v16                              // 0000000156E0: 2406208A
	v_lshl_or_b32 v3, s2, 13, v3                               // 0000000156E4: D2000003 040D1A02
	v_or_b32_e32 v4, 0x1000, v3                                // 0000000156EC: 280806FF 00001000
	v_mul_lo_u32 v106, s21, v4                                 // 0000000156F4: D285006A 00020815
	v_mul_lo_u32 v107, s21, v3                                 // 0000000156FC: D285006B 00020615
	v_add_u32_e32 v110, -1, v2                                 // 000000015704: 68DC04C1
	v_lshlrev_b32_e32 v111, 2, v11                             // 000000015708: 24DE1682
	s_lshl_b32 s18, s3, 8                                      // 00000001570C: 8E128803
	s_mul_i32 s13, s8, 12                                      // 000000015710: 920D8C08
	s_add_i32 s13, s18, s13                                    // 000000015714: 810D0D12
	v_mov_b32_e32 v112, s13                                    // 000000015718: 7EE0020D
	s_lshl_b32 s13, s8, 3                                      // 00000001571C: 8E0D8308
	s_add_i32 s18, s18, s13                                    // 000000015720: 81120D12
	v_mov_b32_e32 v113, s18                                    // 000000015724: 7EE20212
	s_add_i32 s15, s15, 12                                     // 000000015728: 810F8C0F
	v_add_u32_e32 v114, s11, v104                              // 00000001572C: 68E4D00B
	v_mov_b32_e32 v13, 0                                       // 000000015730: 7E1A0280
	v_mov_b32_e32 v115, 0xffffff80                             // 000000015734: 7EE602FF FFFFFF80
	s_mov_b32 s20, s14                                         // 00000001573C: BE94000E
	s_mov_b32 s21, s0                                          // 000000015740: BE950000
	s_mov_b32 s28, s6                                          // 000000015744: BE9C0006
	s_mov_b32 s18, s41                                         // 000000015748: BE920029
	v_mov_b32_e32 v12, 0                                       // 00000001574C: 7E180280
	v_mov_b32_e32 v11, 0                                       // 000000015750: 7E160280
	v_mov_b32_e32 v10, 0                                       // 000000015754: 7E140280
	v_mov_b32_e32 v5, 0                                        // 000000015758: 7E0A0280
	v_mov_b32_e32 v4, 0                                        // 00000001575C: 7E080280
	v_mov_b32_e32 v3, 0                                        // 000000015760: 7E060280
	v_mov_b32_e32 v2, 0                                        // 000000015764: 7E040280
	v_mov_b32_e32 v17, 0                                       // 000000015768: 7E220280
	v_mov_b32_e32 v16, 0                                       // 00000001576C: 7E200280
	v_mov_b32_e32 v15, 0                                       // 000000015770: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000015774: 7E1C0280
	v_mov_b32_e32 v9, 0                                        // 000000015778: 7E120280
	v_mov_b32_e32 v8, 0                                        // 00000001577C: 7E100280
	v_mov_b32_e32 v7, 0                                        // 000000015780: 7E0E0280
	v_mov_b32_e32 v6, 0                                        // 000000015784: 7E0C0280
	v_mov_b32_e32 v21, 0                                       // 000000015788: 7E2A0280
	v_mov_b32_e32 v20, 0                                       // 00000001578C: 7E280280
	v_mov_b32_e32 v19, 0                                       // 000000015790: 7E260280
	v_mov_b32_e32 v18, 0                                       // 000000015794: 7E240280
	v_mov_b32_e32 v29, 0                                       // 000000015798: 7E3A0280
	v_mov_b32_e32 v28, 0                                       // 00000001579C: 7E380280
	v_mov_b32_e32 v27, 0                                       // 0000000157A0: 7E360280
	v_mov_b32_e32 v26, 0                                       // 0000000157A4: 7E340280
	v_mov_b32_e32 v25, 0                                       // 0000000157A8: 7E320280
	v_mov_b32_e32 v24, 0                                       // 0000000157AC: 7E300280
	v_mov_b32_e32 v23, 0                                       // 0000000157B0: 7E2E0280
	v_mov_b32_e32 v22, 0                                       // 0000000157B4: 7E2C0280
	ds_read_b128 v[86:89], v94                                 // 0000000157B8: D9FE0000 5600005E
	ds_read_b128 v[78:81], v94 offset:2048                     // 0000000157C0: D9FE0800 4E00005E
	ds_read_b128 v[82:85], v95                                 // 0000000157C8: D9FE0000 5200005F
	ds_read_b128 v[74:77], v95 offset:2048                     // 0000000157D0: D9FE0800 4A00005F
	ds_read_b128 v[70:73], v94 offset:4096                     // 0000000157D8: D9FE1000 4600005E
	ds_read_b128 v[62:65], v94 offset:6144                     // 0000000157E0: D9FE1800 3E00005E
	ds_read_b128 v[66:69], v95 offset:4096                     // 0000000157E8: D9FE1000 4200005F
	ds_read_b128 v[58:61], v95 offset:6144                     // 0000000157F0: D9FE1800 3A00005F
	v_mov_b32_e32 v33, 0                                       // 0000000157F8: 7E420280
	v_mov_b32_e32 v32, 0                                       // 0000000157FC: 7E400280
	v_mov_b32_e32 v31, 0                                       // 000000015800: 7E3E0280
	v_mov_b32_e32 v30, 0                                       // 000000015804: 7E3C0280
	s_waitcnt vmcnt(8) lgkmcnt(7)                              // 000000015808: BF8C0778
	v_mfma_f32_16x16x32_fp8_fp8 v[122:125], v[46:47], v[86:87], 0// 00000001580C: D3F3007A 0202AD2E
	v_mfma_f32_16x16x32_fp8_fp8 v[130:133], v[42:43], v[86:87], 0// 000000015814: D3F30082 0202AD2A
	s_waitcnt lgkmcnt(5)                                       // 00000001581C: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[140:143], v[46:47], v[78:79], 0// 000000015820: D3F3008C 02029D2E
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[42:43], v[78:79], 0// 000000015828: D3F30088 02029D2A
	s_waitcnt lgkmcnt(3)                                       // 000000015830: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[118:121], v[46:47], v[70:71], 0// 000000015834: D3F30076 02028D2E
	v_mfma_f32_16x16x32_fp8_fp8 v[148:151], v[42:43], v[70:71], 0// 00000001583C: D3F30094 02028D2A
	s_waitcnt lgkmcnt(1)                                       // 000000015844: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[144:147], v[46:47], v[62:63], 0// 000000015848: D3F30090 02027D2E
	v_mfma_f32_16x16x32_fp8_fp8 v[126:129], v[42:43], v[62:63], 0// 000000015850: D3F3007E 02027D2A
	v_mfma_f32_16x16x32_fp8_fp8 v[122:125], v[48:49], v[88:89], v[122:125]// 000000015858: D3F3007A 05EAB130
	v_mfma_f32_16x16x32_fp8_fp8 v[132:135], v[44:45], v[88:89], v[130:133]// 000000015860: D3F30084 060AB12C
	v_mfma_f32_16x16x32_fp8_fp8 v[140:143], v[48:49], v[80:81], v[140:143]// 000000015868: D3F3008C 0632A130
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[44:45], v[80:81], v[136:139]// 000000015870: D3F30088 0622A12C
	v_mfma_f32_16x16x32_fp8_fp8 v[118:121], v[48:49], v[72:73], v[118:121]// 000000015878: D3F30076 05DA9130
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[44:45], v[72:73], v[148:151]// 000000015880: D3F30046 0652912C
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[48:49], v[64:65], v[144:147]// 000000015888: D3F30056 06428130
	v_mfma_f32_16x16x32_fp8_fp8 v[128:131], v[44:45], v[64:65], v[126:129]// 000000015890: D3F30080 05FA812C
	s_waitcnt vmcnt(7)                                         // 000000015898: BF8C0F77
	v_mfma_f32_16x16x32_fp8_fp8 v[124:127], v[38:39], v[82:83], v[122:125]// 00000001589C: D3F3007C 05EAA526
	v_mfma_f32_16x16x32_fp8_fp8 v[132:135], v[34:35], v[82:83], v[132:135]// 0000000158A4: D3F30084 0612A522
	v_mfma_f32_16x16x32_fp8_fp8 v[78:81], v[38:39], v[74:75], v[140:143]// 0000000158AC: D3F3004E 06329526
	v_mfma_f32_16x16x32_fp8_fp8 v[144:147], v[34:35], v[74:75], v[136:139]// 0000000158B4: D3F30090 06229522
	v_add_u32_e32 v83, v96, v107                               // 0000000158BC: 68A6D760
	v_add_u32_e32 v151, v103, v104                             // 0000000158C0: 692ED167
	v_add_u32_e32 v152, v96, v106                              // 0000000158C4: 6930D560
	s_waitcnt lgkmcnt(1)                                       // 0000000158C8: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[38:39], v[66:67], v[118:121]// 0000000158CC: D3F3002E 05DA8526
	v_ashrrev_i32_e32 v82, 31, v108                            // 0000000158D4: 22A4D89F
	v_add_u32_e32 v117, -1, v108                               // 0000000158D8: 68EAD8C1
	v_add_u32_e32 v150, v103, v114                             // 0000000158DC: 692CE567
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[34:35], v[66:67], v[70:73]// 0000000158E0: D3F3002A 051A8522
	buffer_load_dwordx4 v[120:123], v83, s[20:23], 0 offen offset:2048// 0000000158E8: E05C1800 80057853
	s_nop 1                                                    // 0000000158F0: BF800001
	buffer_load_dwordx4 v[72:75], v152, s[20:23], 0 offen offset:2048// 0000000158F4: E05C1800 80054898
	buffer_load_dwordx4 v[62:65], v152, s[20:23], 0 offen offset:3072// 0000000158FC: E05C1C00 80053E98
	s_waitcnt lgkmcnt(0)                                       // 000000015904: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[38:39], v[58:59], v[86:89]// 000000015908: D3F30088 055A7526
	s_nop 2                                                    // 000000015910: BF800002
	buffer_load_dwordx4 v[86:89], v83, s[20:23], 0 offen offset:3072// 000000015914: E05C1C00 80055653
	v_add_u32_e32 v118, 0x1000, v83                            // 00000001591C: 68ECA6FF 00001000
	s_waitcnt lgkmcnt(0)                                       // 000000015924: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[128:131], v[34:35], v[58:59], v[128:131]// 000000015928: D3F30080 06027522
	s_barrier                                                  // 000000015930: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[124:127], v[40:41], v[84:85], v[124:127]// 000000015934: D3F3007C 05F2A928
	s_waitcnt vmcnt(10)                                        // 00000001593C: BF8C0F7A
	ds_write_b128 v116, v[54:57]                               // 000000015940: D9BE0000 00003674
	v_lshrrev_b32_e32 v35, 29, v82                             // 000000015948: 2046A49D
	v_ashrrev_i32_e32 v34, 31, v117                            // 00000001594C: 2244EA9F
	v_mfma_f32_16x16x32_fp8_fp8 v[82:85], v[36:37], v[84:85], v[132:135]// 000000015950: D3F30052 0612A924
	buffer_load_dwordx4 v[140:143], v151, s[24:27], 0 offen offset:256// 000000015958: E05C1100 80068C97
	s_nop 1                                                    // 000000015960: BF800001
	buffer_load_dwordx4 v[132:135], v150, s[24:27], 0 offen offset:256// 000000015964: E05C1100 80068496
	v_add_u32_e32 v35, v108, v35                               // 00000001596C: 6846476C
	v_mfma_f32_16x16x32_fp8_fp8 v[78:81], v[40:41], v[76:77], v[78:81]// 000000015970: D3F3004E 053A9928
	v_lshrrev_b32_e32 v34, 29, v34                             // 000000015978: 2044449D
	v_and_b32_e32 v35, -8, v35                                 // 00000001597C: 264646C8
	v_add_u32_e32 v34, v117, v34                               // 000000015980: 68444575
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[36:37], v[76:77], v[144:147]// 000000015984: D3F30036 06429924
	v_sub_u32_e32 v35, v108, v35                               // 00000001598C: 6A46476C
	v_and_b32_e32 v34, -8, v34                                 // 000000015990: 264444C8
	v_xor_b32_e32 v71, v35, v101                               // 000000015994: 2A8ECB23
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[40:41], v[68:69], v[46:49]// 000000015998: D3F3002E 04BA8928
	v_sub_u32_e32 v35, v117, v34                               // 0000000159A0: 6A464575
	v_sub_u32_e32 v34, v71, v105                               // 0000000159A4: 6A44D347
	v_xor_b32_e32 v105, v35, v101                              // 0000000159A8: 2AD2CB23
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[36:37], v[68:69], v[42:45]// 0000000159AC: D3F3002A 04AA8924
	v_lshlrev_b32_e32 v34, 4, v34                              // 0000000159B4: 24444484
	v_sub_u32_e32 v35, v105, v71                               // 0000000159B8: 6A468F69
	v_add3_u32 v34, v116, v109, v34                            // 0000000159BC: D1FF0022 048ADB74
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[40:41], v[60:61], v[136:139]// 0000000159C4: D3F30026 06227928
	v_lshl_add_u32 v117, v35, 4, v115                          // 0000000159CC: D1FD0075 05CD0923
	s_waitcnt vmcnt(11)                                        // 0000000159D4: BF8C0F7B
	ds_write_b128 v34, v[50:53]                                // 0000000159D8: D9BE0000 00003222
	v_add_u32_e32 v70, v34, v117                               // 0000000159E0: 688CEB22
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[36:37], v[60:61], v[128:131]// 0000000159E4: D3F30022 06027924
	v_fmac_f32_e32 v30, v124, v93                              // 0000000159EC: 763CBB7C
	v_fmac_f32_e32 v31, v125, v93                              // 0000000159F0: 763EBB7D
	v_fmac_f32_e32 v32, v126, v93                              // 0000000159F4: 7640BB7E
	v_fmac_f32_e32 v33, v127, v93                              // 0000000159F8: 7642BB7F
	v_fmac_f32_e32 v22, v82, v93                               // 0000000159FC: 762CBB52
	v_fmac_f32_e32 v23, v83, v93                               // 000000015A00: 762EBB53
	v_fmac_f32_e32 v24, v84, v93                               // 000000015A04: 7630BB54
	v_fmac_f32_e32 v25, v85, v93                               // 000000015A08: 7632BB55
	v_fmac_f32_e32 v26, v78, v92                               // 000000015A0C: 7634B94E
	v_fmac_f32_e32 v27, v79, v92                               // 000000015A10: 7636B94F
	v_fmac_f32_e32 v28, v80, v92                               // 000000015A14: 7638B950
	v_fmac_f32_e32 v29, v81, v92                               // 000000015A18: 763AB951
	v_fmac_f32_e32 v18, v54, v92                               // 000000015A1C: 7624B936
	v_fmac_f32_e32 v19, v55, v92                               // 000000015A20: 7626B937
	v_fmac_f32_e32 v20, v56, v92                               // 000000015A24: 7628B938
	v_fmac_f32_e32 v21, v57, v92                               // 000000015A28: 762AB939
	v_fmac_f32_e32 v6, v46, v90                                // 000000015A2C: 760CB52E
	v_fmac_f32_e32 v7, v47, v90                                // 000000015A30: 760EB52F
	v_fmac_f32_e32 v8, v48, v90                                // 000000015A34: 7610B530
	v_fmac_f32_e32 v9, v49, v90                                // 000000015A38: 7612B531
	v_fmac_f32_e32 v14, v42, v90                               // 000000015A3C: 761CB52A
	v_fmac_f32_e32 v15, v43, v90                               // 000000015A40: 761EB52B
	v_fmac_f32_e32 v16, v44, v90                               // 000000015A44: 7620B52C
	v_fmac_f32_e32 v17, v45, v90                               // 000000015A48: 7622B52D
	v_fmac_f32_e32 v2, v38, v91                                // 000000015A4C: 7604B726
	v_fmac_f32_e32 v3, v39, v91                                // 000000015A50: 7606B727
	v_fmac_f32_e32 v4, v40, v91                                // 000000015A54: 7608B728
	v_fmac_f32_e32 v5, v41, v91                                // 000000015A58: 760AB729
	v_fmac_f32_e32 v10, v34, v91                               // 000000015A5C: 7614B722
	v_fmac_f32_e32 v11, v35, v91                               // 000000015A60: 7616B723
	v_fmac_f32_e32 v12, v36, v91                               // 000000015A64: 7618B724
	v_fmac_f32_e32 v13, v37, v91                               // 000000015A68: 761AB725
	s_waitcnt lgkmcnt(0)                                       // 000000015A6C: BF8CC07F
	s_barrier                                                  // 000000015A70: BF8A0000
	ds_read_b128 v[38:41], v94                                 // 000000015A74: D9FE0000 2600005E
	ds_read_b128 v[34:37], v95                                 // 000000015A7C: D9FE0000 2200005F
	ds_read_b128 v[54:57], v94 offset:2048                     // 000000015A84: D9FE0800 3600005E
	ds_read_b128 v[50:53], v95 offset:2048                     // 000000015A8C: D9FE0800 3200005F
	ds_read_b128 v[90:93], v94 offset:4096                     // 000000015A94: D9FE1000 5A00005E
	ds_read_b128 v[80:83], v95 offset:4096                     // 000000015A9C: D9FE1000 5000005F
	ds_read_b128 v[76:79], v94 offset:6144                     // 000000015AA4: D9FE1800 4C00005E
	ds_read_b128 v[58:61], v95 offset:6144                     // 000000015AAC: D9FE1800 3A00005F
	s_waitcnt vmcnt(5) lgkmcnt(7)                              // 000000015AB4: BF8C0775
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[120:121], v[38:39], 0// 000000015AB8: D3F3002A 02024D78
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[122:123], v[40:41], v[42:45]// 000000015AC0: D3F3002A 04AA517A
	s_waitcnt vmcnt(4)                                         // 000000015AC8: BF8C0F74
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[72:73], v[38:39], 0// 000000015ACC: D3F3002E 02024D48
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[74:75], v[40:41], v[46:49]// 000000015AD4: D3F30026 04BA514A
	s_waitcnt vmcnt(2) lgkmcnt(6)                              // 000000015ADC: BF8C0672
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[86:87], v[34:35], v[42:45]// 000000015AE0: D3F3002A 04AA4556
	s_nop 3                                                    // 000000015AE8: BF800003
	v_add_u32_e32 v46, v111, v113                              // 000000015AEC: 685CE36F
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[62:63], v[34:35], v[38:41]// 000000015AF0: D3F30026 049A453E
	buffer_load_dword v149, v46, s[28:31], 0 offen             // 000000015AF8: E0501000 8007952E
	buffer_load_dword v148, v46, s[28:31], 0 offen offset:64   // 000000015B00: E0501040 8007942E
	buffer_load_dword v146, v46, s[28:31], 0 offen offset:128  // 000000015B08: E0501080 8007922E
	buffer_load_dword v147, v46, s[28:31], 0 offen offset:192  // 000000015B10: E05010C0 8007932E
	v_mfma_f32_16x16x32_fp8_fp8 v[128:131], v[88:89], v[36:37], v[42:45]// 000000015B18: D3F30080 04AA4958
	s_add_i32 s6, s15, -4                                      // 000000015B20: 8106C40F
	v_mov_b32_e32 v34, s6                                      // 000000015B24: 7E440206
	buffer_load_dword v144, v34, s[16:19], 0 offen             // 000000015B28: E0501000 80049022
	v_mfma_f32_16x16x32_fp8_fp8 v[124:127], v[64:65], v[36:37], v[38:41]// 000000015B30: D3F3007C 049A4940
	v_add_u32_e32 v34, 0x1000, v152                            // 000000015B38: 684530FF 00001000
	buffer_load_dwordx4 v[42:45], v34, s[20:23], 0 offen       // 000000015B40: E05C1000 80052A22
	s_nop 0                                                    // 000000015B48: BF800000
	buffer_load_dwordx4 v[34:37], v34, s[20:23], 0 offen offset:1024// 000000015B4C: E05C1400 80052222
	s_waitcnt lgkmcnt(5)                                       // 000000015B54: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[120:121], v[54:55], 0// 000000015B58: D3F30042 02026D78
	buffer_load_dwordx4 v[46:49], v118, s[20:23], 0 offen      // 000000015B60: E05C1000 80052E76
	buffer_load_dwordx4 v[38:41], v118, s[20:23], 0 offen offset:1024// 000000015B68: E05C1400 80052676
	s_waitcnt lgkmcnt(0)                                       // 000000015B70: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[122:123], v[56:57], v[66:69]// 000000015B74: D3F30042 050A717A
	s_barrier                                                  // 000000015B7C: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[72:73], v[54:55], 0// 000000015B80: D3F30088 02026D48
	s_waitcnt vmcnt(10)                                        // 000000015B88: BF8C0F7A
	ds_write_b128 v70, v[140:143]                              // 000000015B8C: D9BE0000 00008C46
	v_sub_u32_e32 v54, v71, v105                               // 000000015B94: 6A6CD347
	v_lshlrev_b32_e32 v118, 4, v54                             // 000000015B98: 24EC6C84
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[74:75], v[56:57], v[136:139]// 000000015B9C: D3F30036 0622714A
	v_add3_u32 v119, v118, s1, v70                             // 000000015BA4: D1FF0077 05180376
	s_waitcnt vmcnt(9)                                         // 000000015BAC: BF8C0F79
	ds_write_b128 v119, v[132:135]                             // 000000015BB0: D9BE0000 00008477
	v_mul_f32_e32 v84, v102, v98                               // 000000015BB8: 0AA8C566
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[86:87], v[50:51], v[66:69]// 000000015BBC: D3F30042 050A6556
	v_fmac_f32_e32 v30, v128, v84                              // 000000015BC4: 763CA980
	v_fmac_f32_e32 v31, v129, v84                              // 000000015BC8: 763EA981
	v_fmac_f32_e32 v32, v130, v84                              // 000000015BCC: 7640A982
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[62:63], v[50:51], v[54:57]// 000000015BD0: D3F30036 04DA653E
	v_fmac_f32_e32 v33, v131, v84                              // 000000015BD8: 7642A983
	v_fmac_f32_e32 v22, v124, v84                              // 000000015BDC: 762CA97C
	v_fmac_f32_e32 v23, v125, v84                              // 000000015BE0: 762EA97D
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[88:89], v[52:53], v[66:69]// 000000015BE4: D3F30044 050A6958
	v_fmac_f32_e32 v24, v126, v84                              // 000000015BEC: 7630A97E
	v_fmac_f32_e32 v25, v127, v84                              // 000000015BF0: 7632A97F
	v_mul_f32_e32 v100, v100, v98                              // 000000015BF4: 0AC8C564
	v_mfma_f32_16x16x32_fp8_fp8 v[124:127], v[64:65], v[52:53], v[54:57]// 000000015BF8: D3F3007C 04DA6940
	v_mul_f32_e32 v85, v99, v98                                // 000000015C00: 0AAAC563
	s_nop 1                                                    // 000000015C04: BF800001
	buffer_load_dwordx4 v[54:57], v151, s[24:27], 0 offen offset:384// 000000015C08: E05C1180 80063697
	buffer_load_dwordx4 v[50:53], v150, s[24:27], 0 offen offset:384// 000000015C10: E05C1180 80063296
	v_mfma_f32_16x16x32_fp8_fp8 v[128:131], v[120:121], v[90:91], 0// 000000015C18: D3F30080 0202B578
	v_mul_f32_e32 v84, v97, v98                                // 000000015C20: 0AA8C561
	v_fmac_f32_e32 v26, v68, v100                              // 000000015C24: 7634C944
	v_fmac_f32_e32 v27, v69, v100                              // 000000015C28: 7636C945
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[122:123], v[92:93], v[128:131]// 000000015C2C: D3F30042 0602B97A
	v_fmac_f32_e32 v28, v70, v100                              // 000000015C34: 7638C946
	v_fmac_f32_e32 v29, v71, v100                              // 000000015C38: 763AC947
	v_fmac_f32_e32 v18, v124, v100                             // 000000015C3C: 7624C97C
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[86:87], v[80:81], v[66:69]// 000000015C40: D3F30042 050AA156
	v_fmac_f32_e32 v19, v125, v100                             // 000000015C48: 7626C97D
	v_fmac_f32_e32 v20, v126, v100                             // 000000015C4C: 7628C97E
	v_fmac_f32_e32 v21, v127, v100                             // 000000015C50: 762AC97F
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[88:89], v[82:83], v[66:69]// 000000015C54: D3F30044 050AA558
	s_nop 6                                                    // 000000015C5C: BF800006
	v_fmac_f32_e32 v6, v68, v85                                // 000000015C60: 760CAB44
	v_add_u32_e32 v116, v119, v117                             // 000000015C64: 68E8EB77
	v_mfma_f32_16x16x32_fp8_fp8 v[124:127], v[72:73], v[90:91], 0// 000000015C68: D3F3007C 0202B548
	v_mfma_f32_16x16x32_fp8_fp8 v[90:93], v[74:75], v[92:93], v[124:127]// 000000015C70: D3F3005A 05F2B94A
	v_mfma_f32_16x16x32_fp8_fp8 v[90:93], v[62:63], v[80:81], v[90:93]// 000000015C78: D3F3005A 056AA13E
	v_mfma_f32_16x16x32_fp8_fp8 v[80:83], v[64:65], v[82:83], v[90:93]// 000000015C80: D3F30050 056AA540
	v_fmac_f32_e32 v7, v69, v85                                // 000000015C88: 760EAB45
	v_fmac_f32_e32 v8, v70, v85                                // 000000015C8C: 7610AB46
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[120:121], v[76:77], 0// 000000015C90: D3F30042 02029978
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[122:123], v[78:79], v[66:69]// 000000015C98: D3F30042 050A9D7A
	v_fmac_f32_e32 v9, v71, v85                                // 000000015CA0: 7612AB47
	s_nop 1                                                    // 000000015CA4: BF800001
	v_fmac_f32_e32 v14, v80, v85                               // 000000015CA8: 761CAB50
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[86:87], v[58:59], v[66:69]// 000000015CAC: D3F30042 050A7556
	v_fmac_f32_e32 v15, v81, v85                               // 000000015CB4: 761EAB51
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[88:89], v[60:61], v[66:69]// 000000015CB8: D3F30044 050A7958
	v_fmac_f32_e32 v16, v82, v85                               // 000000015CC0: 7620AB52
	v_fmac_f32_e32 v17, v83, v85                               // 000000015CC4: 7622AB53
	v_mfma_f32_16x16x32_fp8_fp8 v[80:83], v[72:73], v[76:77], 0// 000000015CC8: D3F30050 02029948
	s_nop 3                                                    // 000000015CD0: BF800003
	v_fmac_f32_e32 v2, v68, v84                                // 000000015CD4: 7604A944
	v_mfma_f32_16x16x32_fp8_fp8 v[72:75], v[74:75], v[78:79], v[80:83]// 000000015CD8: D3F30048 05429D4A
	v_fmac_f32_e32 v3, v69, v84                                // 000000015CE0: 7606A945
	v_fmac_f32_e32 v4, v70, v84                                // 000000015CE4: 7608A946
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[62:63], v[58:59], v[72:75]// 000000015CE8: D3F30042 0522753E
	v_fmac_f32_e32 v5, v71, v84                                // 000000015CF0: 760AA947
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[64:65], v[60:61], v[66:69]// 000000015CF4: D3F3003A 050A7940
	s_nop 6                                                    // 000000015CFC: BF800006
	v_fmac_f32_e32 v10, v58, v84                               // 000000015D00: 7614A93A
	v_fmac_f32_e32 v11, v59, v84                               // 000000015D04: 7616A93B
	v_fmac_f32_e32 v12, v60, v84                               // 000000015D08: 7618A93C
	v_fmac_f32_e32 v13, v61, v84                               // 000000015D0C: 761AA93D
	s_waitcnt lgkmcnt(0)                                       // 000000015D10: BF8CC07F
	s_barrier                                                  // 000000015D14: BF8A0000
	ds_read_b128 v[86:89], v94                                 // 000000015D18: D9FE0000 5600005E
	ds_read_b128 v[82:85], v95                                 // 000000015D20: D9FE0000 5200005F
	ds_read_b128 v[78:81], v94 offset:2048                     // 000000015D28: D9FE0800 4E00005E
	ds_read_b128 v[74:77], v95 offset:2048                     // 000000015D30: D9FE0800 4A00005F
	ds_read_b128 v[70:73], v94 offset:4096                     // 000000015D38: D9FE1000 4600005E
	ds_read_b128 v[66:69], v95 offset:4096                     // 000000015D40: D9FE1000 4200005F
	ds_read_b128 v[62:65], v94 offset:6144                     // 000000015D48: D9FE1800 3E00005E
	ds_read_b128 v[58:61], v95 offset:6144                     // 000000015D50: D9FE1800 3A00005F
	v_add_u32_e32 v90, v111, v112                              // 000000015D58: 68B4E16F
	v_mov_b32_e32 v91, s15                                     // 000000015D5C: 7EB6020F
	buffer_load_dword v102, v90, s[28:31], 0 offen             // 000000015D60: E0501000 8007665A
	buffer_load_dword v100, v90, s[28:31], 0 offen offset:64   // 000000015D68: E0501040 8007645A
	buffer_load_dword v99, v90, s[28:31], 0 offen offset:128   // 000000015D70: E0501080 8007635A
	buffer_load_dword v97, v90, s[28:31], 0 offen offset:192   // 000000015D78: E05010C0 8007615A
	buffer_load_dword v98, v91, s[16:19], 0 offen              // 000000015D80: E0501000 8004625B
	s_waitcnt vmcnt(11)                                        // 000000015D88: BF8C0F7B
	v_pk_mul_f32 v[92:93], v[144:145], v[148:149] op_sel_hi:[0,1]// 000000015D8C: D3B1405C 10032990
	v_pk_mul_f32 v[90:91], v[144:145], v[146:147] op_sel_hi:[0,1]// 000000015D94: D3B1405A 10032590
	s_add_i32 s34, s34, 2                                      // 000000015D9C: 81228222
	v_add_u32_e32 v106, 0x1000, v106                           // 000000015DA0: 68D4D4FF 00001000
	v_add_u32_e32 v107, 0x1000, v107                           // 000000015DA8: 68D6D6FF 00001000
	v_add_u32_e32 v108, v108, v110                             // 000000015DB0: 68D8DD6C
	v_add_u32_e32 v112, s13, v112                              // 000000015DB4: 68E0E00D
	v_add_u32_e32 v113, s13, v113                              // 000000015DB8: 68E2E20D
	s_add_i32 s15, s15, 8                                      // 000000015DBC: 810F880F
	v_add_u32_e32 v114, 0x100, v114                            // 000000015DC0: 68E4E4FF 00000100
	s_cmp_lt_i32 s34, s7                                       // 000000015DC8: BF040722
	v_add_u32_e32 v104, 0x100, v104                            // 000000015DCC: 68D0D0FF 00000100
	s_cbranch_scc1 65164                                       // 000000015DD4: BF85FE8C <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi128ELi128ELi16ELi16ELi16ELi16ELi4ELi2ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x608>
	s_waitcnt vmcnt(8) lgkmcnt(7)                              // 000000015DD8: BF8C0778
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[46:47], v[86:87], 0// 000000015DDC: D3F3006C 0202AD2E
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[48:49], v[88:89], v[108:111]// 000000015DE4: D3F3006C 05B2B130
	s_waitcnt vmcnt(7) lgkmcnt(6)                              // 000000015DEC: BF8C0677
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[38:39], v[82:83], v[108:111]// 000000015DF0: D3F3006C 05B2A526
	v_mfma_f32_16x16x32_fp8_fp8 v[124:127], v[40:41], v[84:85], v[108:111]// 000000015DF8: D3F3007C 05B2A928
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[42:43], v[86:87], 0// 000000015E00: D3F3006C 0202AD2A
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[44:45], v[88:89], v[108:111]// 000000015E08: D3F30056 05B2B12C
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[34:35], v[82:83], v[86:89]// 000000015E10: D3F30056 055AA522
	v_add_u32_e32 v103, v96, v107                              // 000000015E18: 68CED760
	v_mfma_f32_16x16x32_fp8_fp8 v[120:123], v[36:37], v[84:85], v[86:89]// 000000015E1C: D3F30078 055AA924
	v_add_u32_e32 v101, v96, v106                              // 000000015E24: 68CAD560
	s_mov_b32 s20, s14                                         // 000000015E28: BE94000E
	s_mov_b32 s21, s0                                          // 000000015E2C: BE950000
	s_waitcnt lgkmcnt(5)                                       // 000000015E30: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[82:85], v[46:47], v[78:79], 0// 000000015E34: D3F30052 02029D2E
	buffer_load_dwordx4 v[108:111], v103, s[20:23], 0 offen offset:2048// 000000015E3C: E05C1800 80056C67
	buffer_load_dwordx4 v[86:89], v101, s[20:23], 0 offen offset:2048// 000000015E44: E05C1800 80055665
	v_subrev_u32_e32 v96, s35, v101                            // 000000015E4C: 6CC0CA23
	v_add_u32_e32 v96, 0xc00, v96                              // 000000015E50: 68C0C0FF 00000C00
	v_mfma_f32_16x16x32_fp8_fp8 v[112:115], v[48:49], v[80:81], v[82:85]// 000000015E58: D3F30070 054AA130
	s_nop 2                                                    // 000000015E60: BF800002
	buffer_load_dwordx4 v[82:85], v101, s[20:23], 0 offen offset:3072// 000000015E64: E05C1C00 80055265
	buffer_load_dwordx4 v[104:107], v96, s[20:23], 0 offen     // 000000015E6C: E05C1000 80056860
	s_waitcnt lgkmcnt(0)                                       // 000000015E74: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[112:115], v[38:39], v[74:75], v[112:115]// 000000015E78: D3F30070 05C29526
	s_barrier                                                  // 000000015E80: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[112:115], v[40:41], v[76:77], v[112:115]// 000000015E84: D3F30070 05C29928
	v_add_u32_e32 v96, v119, v117                              // 000000015E8C: 68C0EB77
	s_waitcnt vmcnt(10)                                        // 000000015E90: BF8C0F7A
	ds_write_b128 v96, v[54:57]                                // 000000015E94: D9BE0000 00003660
	v_add_u32_e32 v96, v96, v118                               // 000000015E9C: 68C0ED60
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[42:43], v[78:79], 0// 000000015EA0: D3F30036 02029D2A
	s_waitcnt vmcnt(9)                                         // 000000015EA8: BF8C0F79
	ds_write_b128 v96, v[50:53] offset:128                     // 000000015EAC: D9BE0080 00003260
	v_fmac_f32_e32 v30, v124, v93                              // 000000015EB4: 763CBB7C
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[44:45], v[80:81], v[54:57]// 000000015EB8: D3F30032 04DAA12C
	v_fmac_f32_e32 v31, v125, v93                              // 000000015EC0: 763EBB7D
	v_fmac_f32_e32 v32, v126, v93                              // 000000015EC4: 7640BB7E
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[34:35], v[74:75], v[50:53]// 000000015EC8: D3F30032 04CA9522
	v_fmac_f32_e32 v33, v127, v93                              // 000000015ED0: 7642BB7F
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[36:37], v[76:77], v[50:53]// 000000015ED4: D3F3004A 04CA9924
	v_fmac_f32_e32 v22, v120, v93                              // 000000015EDC: 762CBB78
	v_fmac_f32_e32 v23, v121, v93                              // 000000015EE0: 762EBB79
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[46:47], v[70:71], 0// 000000015EE4: D3F30032 02028D2E
	v_fmac_f32_e32 v24, v122, v93                              // 000000015EEC: 7630BB7A
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[48:49], v[72:73], v[50:53]// 000000015EF0: D3F30032 04CA9130
	v_fmac_f32_e32 v25, v123, v93                              // 000000015EF8: 7632BB7B
	v_fmac_f32_e32 v26, v112, v92                              // 000000015EFC: 7634B970
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[38:39], v[66:67], v[50:53]// 000000015F00: D3F30032 04CA8526
	v_fmac_f32_e32 v27, v113, v92                              // 000000015F08: 7636B971
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[40:41], v[68:69], v[50:53]// 000000015F0C: D3F30036 04CA8928
	v_fmac_f32_e32 v28, v114, v92                              // 000000015F14: 7638B972
	v_fmac_f32_e32 v29, v115, v92                              // 000000015F18: 763AB973
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[42:43], v[70:71], 0// 000000015F1C: D3F30032 02028D2A
	v_fmac_f32_e32 v18, v74, v92                               // 000000015F24: 7624B94A
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[44:45], v[72:73], v[50:53]// 000000015F28: D3F30032 04CA912C
	v_fmac_f32_e32 v19, v75, v92                               // 000000015F30: 7626B94B
	v_fmac_f32_e32 v20, v76, v92                               // 000000015F34: 7628B94C
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[34:35], v[66:67], v[50:53]// 000000015F38: D3F30032 04CA8522
	v_fmac_f32_e32 v21, v77, v92                               // 000000015F40: 762AB94D
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[36:37], v[68:69], v[50:53]// 000000015F44: D3F30032 04CA8924
	v_fmac_f32_e32 v6, v54, v90                                // 000000015F4C: 760CB536
	v_fmac_f32_e32 v7, v55, v90                                // 000000015F50: 760EB537
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[46:47], v[62:63], 0// 000000015F54: D3F30042 02027D2E
	v_fmac_f32_e32 v8, v56, v90                                // 000000015F5C: 7610B538
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[48:49], v[64:65], v[66:69]// 000000015F60: D3F3002E 050A8130
	v_fmac_f32_e32 v9, v57, v90                                // 000000015F68: 7612B539
	s_nop 0                                                    // 000000015F6C: BF800000
	v_fmac_f32_e32 v14, v50, v90                               // 000000015F70: 761CB532
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[38:39], v[58:59], v[46:49]// 000000015F74: D3F3002E 04BA7526
	v_fmac_f32_e32 v15, v51, v90                               // 000000015F7C: 761EB533
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[40:41], v[60:61], v[46:49]// 000000015F80: D3F3002E 04BA7928
	v_fmac_f32_e32 v16, v52, v90                               // 000000015F88: 7620B534
	v_fmac_f32_e32 v17, v53, v90                               // 000000015F8C: 7622B535
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[42:43], v[62:63], 0// 000000015F90: D3F30026 02027D2A
	s_nop 3                                                    // 000000015F98: BF800003
	v_fmac_f32_e32 v2, v46, v91                                // 000000015F9C: 7604B72E
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[44:45], v[64:65], v[38:41]// 000000015FA0: D3F30026 049A812C
	v_fmac_f32_e32 v3, v47, v91                                // 000000015FA8: 7606B72F
	v_fmac_f32_e32 v4, v48, v91                                // 000000015FAC: 7608B730
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[34:35], v[58:59], v[38:41]// 000000015FB0: D3F30026 049A7522
	v_fmac_f32_e32 v5, v49, v91                                // 000000015FB8: 760AB731
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[36:37], v[60:61], v[38:41]// 000000015FBC: D3F30022 049A7924
	s_nop 6                                                    // 000000015FC4: BF800006
	v_fmac_f32_e32 v10, v34, v91                               // 000000015FC8: 7614B722
	v_fmac_f32_e32 v11, v35, v91                               // 000000015FCC: 7616B723
	v_fmac_f32_e32 v12, v36, v91                               // 000000015FD0: 7618B724
	v_fmac_f32_e32 v13, v37, v91                               // 000000015FD4: 761AB725
	s_waitcnt lgkmcnt(0)                                       // 000000015FD8: BF8CC07F
	s_barrier                                                  // 000000015FDC: BF8A0000
	ds_read_b128 v[44:47], v94                                 // 000000015FE0: D9FE0000 2C00005E
	ds_read_b128 v[36:39], v94 offset:2048                     // 000000015FE8: D9FE0800 2400005E
	s_waitcnt vmcnt(3) lgkmcnt(1)                              // 000000015FF0: BF8C0173
	v_mfma_f32_16x16x32_fp8_fp8 v[40:43], v[108:109], v[44:45], 0// 000000015FF4: D3F30028 0202596C
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[110:111], v[46:47], v[40:43]// 000000015FFC: D3F30030 04A25D6E
	s_nop 5                                                    // 000000016004: BF800005
	ds_read_b128 v[40:43], v95                                 // 000000016008: D9FE0000 2800005F
	ds_read_b128 v[52:55], v95 offset:2048                     // 000000016010: D9FE0800 3400005F
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 000000016018: BF8C0170
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[104:105], v[40:41], v[48:51]// 00000001601C: D3F30030 04C25168
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[106:107], v[42:43], v[48:51]// 000000016024: D3F30044 04C2556A
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[86:87], v[44:45], 0// 00000001602C: D3F30030 02025956
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[88:89], v[46:47], v[48:51]// 000000016034: D3F3002C 04C25D58
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[82:83], v[40:41], v[44:47]// 00000001603C: D3F3002C 04B25152
	v_mfma_f32_16x16x32_fp8_fp8 v[40:43], v[84:85], v[42:43], v[44:47]// 000000016044: D3F30028 04B25554
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[108:109], v[36:37], 0// 00000001604C: D3F3002C 0202496C
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[110:111], v[38:39], v[44:47]// 000000016054: D3F3002C 04B24D6E
	s_mul_i32 s6, s33, s10                                     // 00000001605C: 92060A21
	s_add_i32 s6, s6, s9                                       // 000000016060: 81060906
	v_mul_f32_e32 v79, v102, v98                               // 000000016064: 0A9EC566
	s_waitcnt lgkmcnt(0)                                       // 000000016068: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[104:105], v[52:53], v[44:47]// 00000001606C: D3F3002C 04B26968
	v_mul_f32_e32 v78, v100, v98                               // 000000016074: 0A9CC564
	v_mul_f32_e32 v77, v99, v98                                // 000000016078: 0A9AC563
	v_mul_f32_e32 v76, v97, v98                                // 00000001607C: 0A98C561
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[106:107], v[54:55], v[44:47]// 000000016080: D3F3003E 04B26D6A
	v_fmac_f32_e32 v30, v68, v79                               // 000000016088: 763C9F44
	ds_read_b128 v[58:61], v94 offset:4096                     // 00000001608C: D9FE1000 3A00005E
	s_nop 0                                                    // 000000016094: BF800000
	ds_read_b128 v[44:47], v94 offset:6144                     // 000000016098: D9FE1800 2C00005E
	v_mfma_f32_16x16x32_fp8_fp8 v[72:75], v[86:87], v[36:37], 0// 0000000160A0: D3F30048 02024956
	ds_read_b128 v[48:51], v95 offset:4096                     // 0000000160A8: D9FE1000 3000005F
	ds_read_b128 v[34:37], v95 offset:6144                     // 0000000160B0: D9FE1800 2200005F
	v_mfma_f32_16x16x32_fp8_fp8 v[72:75], v[88:89], v[38:39], v[72:75]// 0000000160B8: D3F30048 05224D58
	v_fmac_f32_e32 v31, v69, v79                               // 0000000160C0: 763E9F45
	v_fmac_f32_e32 v32, v70, v79                               // 0000000160C4: 76409F46
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[82:83], v[52:53], v[72:75]// 0000000160C8: D3F30042 05226952
	v_fmac_f32_e32 v33, v71, v79                               // 0000000160D0: 76429F47
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[84:85], v[54:55], v[66:69]// 0000000160D4: D3F30036 050A6D54
	v_fmac_f32_e32 v22, v40, v79                               // 0000000160DC: 762C9F28
	v_fmac_f32_e32 v23, v41, v79                               // 0000000160E0: 762E9F29
	s_waitcnt lgkmcnt(3)                                       // 0000000160E4: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[108:109], v[58:59], 0// 0000000160E8: D3F30026 0202756C
	v_fmac_f32_e32 v24, v42, v79                               // 0000000160F0: 76309F2A
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[110:111], v[60:61], v[38:41]// 0000000160F4: D3F30026 049A796E
	v_fmac_f32_e32 v25, v43, v79                               // 0000000160FC: 76329F2B
	v_fmac_f32_e32 v26, v62, v78                               // 000000016100: 76349D3E
	s_waitcnt lgkmcnt(1)                                       // 000000016104: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[104:105], v[48:49], v[38:41]// 000000016108: D3F30026 049A6168
	v_fmac_f32_e32 v27, v63, v78                               // 000000016110: 76369D3F
	v_mfma_f32_16x16x32_fp8_fp8 v[40:43], v[106:107], v[50:51], v[38:41]// 000000016114: D3F30028 049A656A
	v_fmac_f32_e32 v28, v64, v78                               // 00000001611C: 76389D40
	v_fmac_f32_e32 v29, v65, v78                               // 000000016120: 763A9D41
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[86:87], v[58:59], 0// 000000016124: D3F3003E 02027556
	v_fmac_f32_e32 v18, v54, v78                               // 00000001612C: 76249D36
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[88:89], v[60:61], v[62:65]// 000000016130: D3F3003A 04FA7958
	v_fmac_f32_e32 v19, v55, v78                               // 000000016138: 76269D37
	v_fmac_f32_e32 v20, v56, v78                               // 00000001613C: 76289D38
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[82:83], v[48:49], v[58:61]// 000000016140: D3F30034 04EA6152
	v_fmac_f32_e32 v21, v57, v78                               // 000000016148: 762A9D39
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[84:85], v[50:51], v[52:55]// 00000001614C: D3F30030 04D26554
	v_fmac_f32_e32 v6, v40, v77                                // 000000016154: 760C9B28
	v_fmac_f32_e32 v7, v41, v77                                // 000000016158: 760E9B29
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[108:109], v[44:45], 0// 00000001615C: D3F30026 0202596C
	v_fmac_f32_e32 v8, v42, v77                                // 000000016164: 76109B2A
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[110:111], v[46:47], v[38:41]// 000000016168: D3F30026 049A5D6E
	v_fmac_f32_e32 v9, v43, v77                                // 000000016170: 76129B2B
	s_nop 0                                                    // 000000016174: BF800000
	v_fmac_f32_e32 v14, v48, v77                               // 000000016178: 761C9B30
	s_waitcnt lgkmcnt(0)                                       // 00000001617C: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[104:105], v[34:35], v[38:41]// 000000016180: D3F30026 049A4568
	v_fmac_f32_e32 v15, v49, v77                               // 000000016188: 761E9B31
	v_mfma_f32_16x16x32_fp8_fp8 v[40:43], v[106:107], v[36:37], v[38:41]// 00000001618C: D3F30028 049A496A
	v_fmac_f32_e32 v16, v50, v77                               // 000000016194: 76209B32
	v_fmac_f32_e32 v17, v51, v77                               // 000000016198: 76229B33
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[86:87], v[44:45], 0// 00000001619C: D3F30030 02025956
	s_nop 3                                                    // 0000000161A4: BF800003
	v_fmac_f32_e32 v2, v40, v76                                // 0000000161A8: 76049928
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[88:89], v[46:47], v[48:51]// 0000000161AC: D3F3002C 04C25D58
	v_fmac_f32_e32 v3, v41, v76                                // 0000000161B4: 76069929
	v_fmac_f32_e32 v4, v42, v76                                // 0000000161B8: 7608992A
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[82:83], v[34:35], v[44:47]// 0000000161BC: D3F30026 04B24552
	v_fmac_f32_e32 v5, v43, v76                                // 0000000161C4: 760A992B
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[84:85], v[36:37], v[38:41]// 0000000161C8: D3F30022 049A4954
	s_nop 6                                                    // 0000000161D0: BF800006
	v_fmac_f32_e32 v10, v34, v76                               // 0000000161D4: 76149922
	v_fmac_f32_e32 v11, v35, v76                               // 0000000161D8: 76169923
	v_fmac_f32_e32 v12, v36, v76                               // 0000000161DC: 76189924
	v_fmac_f32_e32 v13, v37, v76                               // 0000000161E0: 761A9925
	v_and_b32_e32 v1, 60, v1                                   // 0000000161E4: 260202BC
	v_lshrrev_b32_e32 v34, 3, v0                               // 0000000161E8: 20440083
	v_lshlrev_b32_e32 v35, 3, v0                               // 0000000161EC: 24460083
	v_and_b32_e32 v35, 56, v35                                 // 0000000161F0: 264646B8
	s_waitcnt lgkmcnt(0)                                       // 0000000161F4: BF8CC07F
	s_barrier                                                  // 0000000161F8: BF8A0000
	v_lshlrev_b32_e32 v0, 8, v0                                // 0000000161FC: 24000088
	v_and_b32_e32 v0, 0xf00, v0                                // 000000016200: 260000FF 00000F00
	v_lshl_or_b32 v1, v1, 2, v0                                // 000000016208: D2000001 04010501
	ds_write_b128 v1, v[30:33]                                 // 000000016210: D9BE0000 00001E01
	ds_write_b128 v1, v[26:29] offset:4096                     // 000000016218: D9BE1000 00001A01
	s_waitcnt lgkmcnt(0)                                       // 000000016220: BF8CC07F
	s_barrier                                                  // 000000016224: BF8A0000
	v_lshlrev_b32_e32 v0, 2, v35                               // 000000016228: 24004682
	v_lshl_or_b32 v36, v34, 8, v0                              // 00000001622C: D2000024 04011122
	ds_read_b128 v[30:33], v36                                 // 000000016234: D9FE0000 1E000024
	ds_read_b128 v[26:29], v36 offset:16                       // 00000001623C: D9FE0010 1A000024
	v_lshl_or_b32 v0, s2, 7, v35                               // 000000016244: D2000000 048D0E02
	v_lshl_or_b32 v37, s3, 6, v34                              // 00000001624C: D2000025 04890C03
	v_mad_u64_u32 v[34:35], s[0:1], v37, s10, v[0:1]           // 000000016254: D1E80022 04001525
	s_waitcnt lgkmcnt(0)                                       // 00000001625C: BF8CC07F
	v_bfe_u32 v44, v28, 16, 1                                  // 000000016260: D1C8002C 0205211C
	v_bfe_u32 v43, v29, 16, 1                                  // 000000016268: D1C8002B 0205211D
	v_bfe_u32 v42, v26, 16, 1                                  // 000000016270: D1C8002A 0205211A
	v_bfe_u32 v41, v27, 16, 1                                  // 000000016278: D1C80029 0205211B
	v_bfe_u32 v40, v32, 16, 1                                  // 000000016280: D1C80028 02052120
	v_bfe_u32 v39, v33, 16, 1                                  // 000000016288: D1C80027 02052121
	v_bfe_u32 v38, v30, 16, 1                                  // 000000016290: D1C80026 0205211E
	v_bfe_u32 v35, v31, 16, 1                                  // 000000016298: D1C80023 0205211F
	s_movk_i32 s14, 0x7fff                                     // 0000000162A0: B00E7FFF
	v_add3_u32 v35, v31, v35, s14                              // 0000000162A4: D1FF0023 003A471F
	v_add3_u32 v38, v30, v38, s14                              // 0000000162AC: D1FF0026 003A4D1E
	v_add3_u32 v39, v33, v39, s14                              // 0000000162B4: D1FF0027 003A4F21
	v_add3_u32 v40, v32, v40, s14                              // 0000000162BC: D1FF0028 003A5120
	v_add3_u32 v41, v27, v41, s14                              // 0000000162C4: D1FF0029 003A531B
	v_add3_u32 v42, v26, v42, s14                              // 0000000162CC: D1FF002A 003A551A
	v_add3_u32 v43, v29, v43, s14                              // 0000000162D4: D1FF002B 003A571D
	v_add3_u32 v44, v28, v44, s14                              // 0000000162DC: D1FF002C 003A591C
	v_lshrrev_b32_e32 v45, 16, v44                             // 0000000162E4: 205A5890
	v_lshrrev_b32_e32 v44, 16, v43                             // 0000000162E8: 20585690
	v_lshrrev_b32_e32 v43, 16, v42                             // 0000000162EC: 20565490
	v_lshrrev_b32_e32 v42, 16, v41                             // 0000000162F0: 20545290
	v_lshrrev_b32_e32 v41, 16, v40                             // 0000000162F4: 20525090
	v_lshrrev_b32_e32 v40, 16, v39                             // 0000000162F8: 20504E90
	v_lshrrev_b32_e32 v39, 16, v38                             // 0000000162FC: 204E4C90
	v_lshrrev_b32_e32 v38, 16, v35                             // 000000016300: 204C4690
	v_mov_b32_e32 v35, 0x7fc0                                  // 000000016304: 7E4602FF 00007FC0
	v_cmp_o_f32_e32 vcc, v28, v28                              // 00000001630C: 7C8E391C
	s_nop 1                                                    // 000000016310: BF800001
	v_cndmask_b32_e32 v28, v35, v45, vcc                       // 000000016314: 00385B23
	v_cmp_o_f32_e32 vcc, v29, v29                              // 000000016318: 7C8E3B1D
	s_nop 1                                                    // 00000001631C: BF800001
	v_cndmask_b32_e32 v29, v35, v44, vcc                       // 000000016320: 003A5923
	s_mov_b32 s11, 0x5040100                                   // 000000016324: BE8B00FF 05040100
	v_perm_b32 v29, v29, v28, s11                              // 00000001632C: D1ED001D 002E391D
	v_cmp_o_f32_e32 vcc, v26, v26                              // 000000016334: 7C8E351A
	s_nop 1                                                    // 000000016338: BF800001
	v_cndmask_b32_e32 v26, v35, v43, vcc                       // 00000001633C: 00345723
	v_cmp_o_f32_e32 vcc, v27, v27                              // 000000016340: 7C8E371B
	s_nop 1                                                    // 000000016344: BF800001
	v_cndmask_b32_e32 v27, v35, v42, vcc                       // 000000016348: 00365523
	v_perm_b32 v28, v27, v26, s11                              // 00000001634C: D1ED001C 002E351B
	v_cmp_o_f32_e32 vcc, v32, v32                              // 000000016354: 7C8E4120
	s_nop 1                                                    // 000000016358: BF800001
	v_cndmask_b32_e32 v26, v35, v41, vcc                       // 00000001635C: 00345323
	v_cmp_o_f32_e32 vcc, v33, v33                              // 000000016360: 7C8E4321
	s_nop 1                                                    // 000000016364: BF800001
	v_cndmask_b32_e32 v27, v35, v40, vcc                       // 000000016368: 00365123
	v_perm_b32 v27, v27, v26, s11                              // 00000001636C: D1ED001B 002E351B
	v_cmp_o_f32_e32 vcc, v30, v30                              // 000000016374: 7C8E3D1E
	s_nop 1                                                    // 000000016378: BF800001
	v_cndmask_b32_e32 v26, v35, v39, vcc                       // 00000001637C: 00344F23
	v_cmp_o_f32_e32 vcc, v31, v31                              // 000000016380: 7C8E3F1F
	s_nop 1                                                    // 000000016384: BF800001
	v_cndmask_b32_e32 v30, v35, v38, vcc                       // 000000016388: 003C4D23
	v_perm_b32 v26, v30, v26, s11                              // 00000001638C: D1ED001A 002E351E
	v_cmp_gt_i32_e64 s[0:1], s9, v0                            // 000000016394: D0C40000 00020009
	v_cmp_gt_i32_e64 s[2:3], s8, v37                           // 00000001639C: D0C40002 00024A08
	s_lshl_b32 s6, s6, 1                                       // 0000000163A4: 8E068106
	s_and_b32 s5, s5, 0xffff                                   // 0000000163A8: 8605FF05 0000FFFF
	s_mov_b32 s7, 0x20000                                      // 0000000163B0: BE8700FF 00020000
	v_bfrev_b32_e32 v30, 1                                     // 0000000163B8: 7E3C5881
	s_and_b64 s[12:13], s[2:3], s[0:1]                         // 0000000163BC: 868C0002
	v_cndmask_b32_e64 v31, v30, 0, s[12:13]                    // 0000000163C0: D100001F 0031011E
	v_lshl_add_u32 v31, v34, 1, v31                            // 0000000163C8: D1FD001F 047D0322
	buffer_store_dwordx4 v[26:29], v31, s[4:7], 0 offen        // 0000000163D0: E07C1000 80011A1F
	s_waitcnt lgkmcnt(0)                                       // 0000000163D8: BF8CC07F
	s_barrier                                                  // 0000000163DC: BF8A0000
	ds_write_b128 v1, v[22:25]                                 // 0000000163E0: D9BE0000 00001601
	ds_write_b128 v1, v[18:21] offset:4096                     // 0000000163E8: D9BE1000 00001201
	s_waitcnt lgkmcnt(0)                                       // 0000000163F0: BF8CC07F
	s_barrier                                                  // 0000000163F4: BF8A0000
	ds_read_b128 v[18:21], v36 offset:16                       // 0000000163F8: D9FE0010 12000024
	ds_read_b128 v[22:25], v36                                 // 000000016400: D9FE0000 16000024
	v_or_b32_e32 v26, 64, v0                                   // 000000016408: 283400C0
	v_add_u32_e32 v0, 64, v34                                  // 00000001640C: 680044C0
	s_waitcnt lgkmcnt(1)                                       // 000000016410: BF8CC17F
	v_bfe_u32 v39, v20, 16, 1                                  // 000000016414: D1C80027 02052114
	v_bfe_u32 v38, v21, 16, 1                                  // 00000001641C: D1C80026 02052115
	v_bfe_u32 v33, v18, 16, 1                                  // 000000016424: D1C80021 02052112
	v_bfe_u32 v32, v19, 16, 1                                  // 00000001642C: D1C80020 02052113
	s_waitcnt lgkmcnt(0)                                       // 000000016434: BF8CC07F
	v_bfe_u32 v31, v24, 16, 1                                  // 000000016438: D1C8001F 02052118
	v_bfe_u32 v29, v25, 16, 1                                  // 000000016440: D1C8001D 02052119
	v_bfe_u32 v28, v22, 16, 1                                  // 000000016448: D1C8001C 02052116
	v_bfe_u32 v27, v23, 16, 1                                  // 000000016450: D1C8001B 02052117
	v_add3_u32 v27, v23, v27, s14                              // 000000016458: D1FF001B 003A3717
	v_add3_u32 v28, v22, v28, s14                              // 000000016460: D1FF001C 003A3916
	v_add3_u32 v29, v25, v29, s14                              // 000000016468: D1FF001D 003A3B19
	v_add3_u32 v31, v24, v31, s14                              // 000000016470: D1FF001F 003A3F18
	v_add3_u32 v32, v19, v32, s14                              // 000000016478: D1FF0020 003A4113
	v_add3_u32 v33, v18, v33, s14                              // 000000016480: D1FF0021 003A4312
	v_add3_u32 v38, v21, v38, s14                              // 000000016488: D1FF0026 003A4D15
	v_add3_u32 v39, v20, v39, s14                              // 000000016490: D1FF0027 003A4F14
	v_lshrrev_b32_e32 v39, 16, v39                             // 000000016498: 204E4E90
	v_lshrrev_b32_e32 v38, 16, v38                             // 00000001649C: 204C4C90
	v_lshrrev_b32_e32 v33, 16, v33                             // 0000000164A0: 20424290
	v_lshrrev_b32_e32 v32, 16, v32                             // 0000000164A4: 20404090
	v_lshrrev_b32_e32 v31, 16, v31                             // 0000000164A8: 203E3E90
	v_lshrrev_b32_e32 v29, 16, v29                             // 0000000164AC: 203A3A90
	v_lshrrev_b32_e32 v28, 16, v28                             // 0000000164B0: 20383890
	v_lshrrev_b32_e32 v27, 16, v27                             // 0000000164B4: 20363690
	v_cmp_o_f32_e32 vcc, v20, v20                              // 0000000164B8: 7C8E2914
	s_nop 1                                                    // 0000000164BC: BF800001
	v_cndmask_b32_e32 v20, v35, v39, vcc                       // 0000000164C0: 00284F23
	v_cmp_o_f32_e32 vcc, v21, v21                              // 0000000164C4: 7C8E2B15
	s_nop 1                                                    // 0000000164C8: BF800001
	v_cndmask_b32_e32 v21, v35, v38, vcc                       // 0000000164CC: 002A4D23
	v_perm_b32 v21, v21, v20, s11                              // 0000000164D0: D1ED0015 002E2915
	v_cmp_o_f32_e32 vcc, v18, v18                              // 0000000164D8: 7C8E2512
	s_nop 1                                                    // 0000000164DC: BF800001
	v_cndmask_b32_e32 v18, v35, v33, vcc                       // 0000000164E0: 00244323
	v_cmp_o_f32_e32 vcc, v19, v19                              // 0000000164E4: 7C8E2713
	s_nop 1                                                    // 0000000164E8: BF800001
	v_cndmask_b32_e32 v19, v35, v32, vcc                       // 0000000164EC: 00264123
	v_perm_b32 v20, v19, v18, s11                              // 0000000164F0: D1ED0014 002E2513
	v_cmp_o_f32_e32 vcc, v24, v24                              // 0000000164F8: 7C8E3118
	s_nop 1                                                    // 0000000164FC: BF800001
	v_cndmask_b32_e32 v18, v35, v31, vcc                       // 000000016500: 00243F23
	v_cmp_o_f32_e32 vcc, v25, v25                              // 000000016504: 7C8E3319
	s_nop 1                                                    // 000000016508: BF800001
	v_cndmask_b32_e32 v19, v35, v29, vcc                       // 00000001650C: 00263B23
	v_perm_b32 v19, v19, v18, s11                              // 000000016510: D1ED0013 002E2513
	v_cmp_o_f32_e32 vcc, v22, v22                              // 000000016518: 7C8E2D16
	s_nop 1                                                    // 00000001651C: BF800001
	v_cndmask_b32_e32 v18, v35, v28, vcc                       // 000000016520: 00243923
	v_cmp_o_f32_e32 vcc, v23, v23                              // 000000016524: 7C8E2F17
	s_nop 1                                                    // 000000016528: BF800001
	v_cndmask_b32_e32 v22, v35, v27, vcc                       // 00000001652C: 002C3723
	v_perm_b32 v18, v22, v18, s11                              // 000000016530: D1ED0012 002E2516
	v_cmp_gt_i32_e32 vcc, s9, v26                              // 000000016538: 7D883409
	s_and_b64 s[2:3], s[2:3], vcc                              // 00000001653C: 86826A02
	v_cndmask_b32_e64 v22, v30, 0, s[2:3]                      // 000000016540: D1000016 0009011E
	v_lshl_add_u32 v22, v0, 1, v22                             // 000000016548: D1FD0016 04590300
	buffer_store_dwordx4 v[18:21], v22, s[4:7], 0 offen        // 000000016550: E07C1000 80011216
	s_waitcnt lgkmcnt(0)                                       // 000000016558: BF8CC07F
	s_barrier                                                  // 00000001655C: BF8A0000
	ds_write_b128 v1, v[14:17]                                 // 000000016560: D9BE0000 00000E01
	ds_write_b128 v1, v[10:13] offset:4096                     // 000000016568: D9BE1000 00000A01
	s_waitcnt lgkmcnt(0)                                       // 000000016570: BF8CC07F
	s_barrier                                                  // 000000016574: BF8A0000
	ds_read_b128 v[10:13], v36 offset:16                       // 000000016578: D9FE0010 0A000024
	ds_read_b128 v[14:17], v36                                 // 000000016580: D9FE0000 0E000024
	v_or_b32_e32 v18, 32, v37                                  // 000000016588: 28244AA0
	s_lshl_b32 s10, s10, 5                                     // 00000001658C: 8E0A850A
	v_add_u32_e32 v0, s10, v0                                  // 000000016590: 6800000A
	s_waitcnt lgkmcnt(1)                                       // 000000016594: BF8CC17F
	v_bfe_u32 v26, v12, 16, 1                                  // 000000016598: D1C8001A 0205210C
	v_bfe_u32 v25, v13, 16, 1                                  // 0000000165A0: D1C80019 0205210D
	v_bfe_u32 v24, v10, 16, 1                                  // 0000000165A8: D1C80018 0205210A
	v_bfe_u32 v23, v11, 16, 1                                  // 0000000165B0: D1C80017 0205210B
	s_waitcnt lgkmcnt(0)                                       // 0000000165B8: BF8CC07F
	v_bfe_u32 v22, v16, 16, 1                                  // 0000000165BC: D1C80016 02052110
	v_bfe_u32 v21, v17, 16, 1                                  // 0000000165C4: D1C80015 02052111
	v_bfe_u32 v20, v14, 16, 1                                  // 0000000165CC: D1C80014 0205210E
	v_bfe_u32 v19, v15, 16, 1                                  // 0000000165D4: D1C80013 0205210F
	v_add3_u32 v19, v15, v19, s14                              // 0000000165DC: D1FF0013 003A270F
	v_add3_u32 v20, v14, v20, s14                              // 0000000165E4: D1FF0014 003A290E
	v_add3_u32 v21, v17, v21, s14                              // 0000000165EC: D1FF0015 003A2B11
	v_add3_u32 v22, v16, v22, s14                              // 0000000165F4: D1FF0016 003A2D10
	v_add3_u32 v23, v11, v23, s14                              // 0000000165FC: D1FF0017 003A2F0B
	v_add3_u32 v24, v10, v24, s14                              // 000000016604: D1FF0018 003A310A
	v_add3_u32 v25, v13, v25, s14                              // 00000001660C: D1FF0019 003A330D
	v_add3_u32 v26, v12, v26, s14                              // 000000016614: D1FF001A 003A350C
	v_lshrrev_b32_e32 v26, 16, v26                             // 00000001661C: 20343490
	v_lshrrev_b32_e32 v25, 16, v25                             // 000000016620: 20323290
	v_lshrrev_b32_e32 v24, 16, v24                             // 000000016624: 20303090
	v_lshrrev_b32_e32 v23, 16, v23                             // 000000016628: 202E2E90
	v_lshrrev_b32_e32 v22, 16, v22                             // 00000001662C: 202C2C90
	v_lshrrev_b32_e32 v21, 16, v21                             // 000000016630: 202A2A90
	v_lshrrev_b32_e32 v20, 16, v20                             // 000000016634: 20282890
	v_lshrrev_b32_e32 v19, 16, v19                             // 000000016638: 20262690
	v_cmp_o_f32_e64 s[2:3], v12, v12                           // 00000001663C: D0470002 0002190C
	s_nop 1                                                    // 000000016644: BF800001
	v_cndmask_b32_e64 v12, v35, v26, s[2:3]                    // 000000016648: D100000C 000A3523
	v_cmp_o_f32_e64 s[2:3], v13, v13                           // 000000016650: D0470002 00021B0D
	s_nop 1                                                    // 000000016658: BF800001
	v_cndmask_b32_e64 v13, v35, v25, s[2:3]                    // 00000001665C: D100000D 000A3323
	v_perm_b32 v13, v13, v12, s11                              // 000000016664: D1ED000D 002E190D
	v_cmp_o_f32_e64 s[2:3], v10, v10                           // 00000001666C: D0470002 0002150A
	s_nop 1                                                    // 000000016674: BF800001
	v_cndmask_b32_e64 v10, v35, v24, s[2:3]                    // 000000016678: D100000A 000A3123
	v_cmp_o_f32_e64 s[2:3], v11, v11                           // 000000016680: D0470002 0002170B
	s_nop 1                                                    // 000000016688: BF800001
	v_cndmask_b32_e64 v11, v35, v23, s[2:3]                    // 00000001668C: D100000B 000A2F23
	v_perm_b32 v12, v11, v10, s11                              // 000000016694: D1ED000C 002E150B
	v_cmp_o_f32_e64 s[2:3], v16, v16                           // 00000001669C: D0470002 00022110
	s_nop 1                                                    // 0000000166A4: BF800001
	v_cndmask_b32_e64 v10, v35, v22, s[2:3]                    // 0000000166A8: D100000A 000A2D23
	v_cmp_o_f32_e64 s[2:3], v17, v17                           // 0000000166B0: D0470002 00022311
	s_nop 1                                                    // 0000000166B8: BF800001
	v_cndmask_b32_e64 v11, v35, v21, s[2:3]                    // 0000000166BC: D100000B 000A2B23
	v_perm_b32 v11, v11, v10, s11                              // 0000000166C4: D1ED000B 002E150B
	v_cmp_o_f32_e64 s[2:3], v14, v14                           // 0000000166CC: D0470002 00021D0E
	s_nop 1                                                    // 0000000166D4: BF800001
	v_cndmask_b32_e64 v10, v35, v20, s[2:3]                    // 0000000166D8: D100000A 000A2923
	v_cmp_o_f32_e64 s[2:3], v15, v15                           // 0000000166E0: D0470002 00021F0F
	s_nop 1                                                    // 0000000166E8: BF800001
	v_cndmask_b32_e64 v14, v35, v19, s[2:3]                    // 0000000166EC: D100000E 000A2723
	v_perm_b32 v10, v14, v10, s11                              // 0000000166F4: D1ED000A 002E150E
	v_cmp_gt_i32_e64 s[2:3], s8, v18                           // 0000000166FC: D0C40002 00022408
	s_and_b64 s[8:9], s[2:3], vcc                              // 000000016704: 86886A02
	v_cndmask_b32_e64 v14, v30, 0, s[8:9]                      // 000000016708: D100000E 0021011E
	v_lshl_add_u32 v0, v0, 1, v14                              // 000000016710: D1FD0000 04390300
	buffer_store_dwordx4 v[10:13], v0, s[4:7], 0 offen         // 000000016718: E07C1000 80010A00
	s_waitcnt lgkmcnt(0)                                       // 000000016720: BF8CC07F
	s_barrier                                                  // 000000016724: BF8A0000
	ds_write_b128 v1, v[6:9]                                   // 000000016728: D9BE0000 00000601
	ds_write_b128 v1, v[2:5] offset:4096                       // 000000016730: D9BE1000 00000201
	s_waitcnt lgkmcnt(0)                                       // 000000016738: BF8CC07F
	s_barrier                                                  // 00000001673C: BF8A0000
	ds_read_b128 v[0:3], v36 offset:16                         // 000000016740: D9FE0010 00000024
	ds_read_b128 v[4:7], v36                                   // 000000016748: D9FE0000 04000024
	v_add_u32_e32 v8, s10, v34                                 // 000000016750: 6810440A
	s_waitcnt lgkmcnt(1)                                       // 000000016754: BF8CC17F
	v_bfe_u32 v16, v2, 16, 1                                   // 000000016758: D1C80010 02052102
	v_bfe_u32 v15, v3, 16, 1                                   // 000000016760: D1C8000F 02052103
	v_bfe_u32 v14, v0, 16, 1                                   // 000000016768: D1C8000E 02052100
	v_bfe_u32 v13, v1, 16, 1                                   // 000000016770: D1C8000D 02052101
	s_waitcnt lgkmcnt(0)                                       // 000000016778: BF8CC07F
	v_bfe_u32 v12, v6, 16, 1                                   // 00000001677C: D1C8000C 02052106
	v_bfe_u32 v11, v7, 16, 1                                   // 000000016784: D1C8000B 02052107
	v_bfe_u32 v10, v4, 16, 1                                   // 00000001678C: D1C8000A 02052104
	v_bfe_u32 v9, v5, 16, 1                                    // 000000016794: D1C80009 02052105
	v_add3_u32 v9, v5, v9, s14                                 // 00000001679C: D1FF0009 003A1305
	v_add3_u32 v10, v4, v10, s14                               // 0000000167A4: D1FF000A 003A1504
	v_add3_u32 v11, v7, v11, s14                               // 0000000167AC: D1FF000B 003A1707
	v_add3_u32 v12, v6, v12, s14                               // 0000000167B4: D1FF000C 003A1906
	v_add3_u32 v13, v1, v13, s14                               // 0000000167BC: D1FF000D 003A1B01
	v_add3_u32 v14, v0, v14, s14                               // 0000000167C4: D1FF000E 003A1D00
	v_add3_u32 v15, v3, v15, s14                               // 0000000167CC: D1FF000F 003A1F03
	v_add3_u32 v16, v2, v16, s14                               // 0000000167D4: D1FF0010 003A2102
	v_cmp_o_f32_e32 vcc, v2, v2                                // 0000000167DC: 7C8E0502
	s_nop 1                                                    // 0000000167E0: BF800001
	v_cndmask_b32_sdwa v2, v35, v16, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 0000000167E4: 000420F9 05060623
	v_cmp_o_f32_e32 vcc, v3, v3                                // 0000000167EC: 7C8E0703
	s_nop 1                                                    // 0000000167F0: BF800001
	v_cndmask_b32_sdwa v3, v35, v15, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 0000000167F4: 00061EF9 05060623
	v_perm_b32 v3, v3, v2, s11                                 // 0000000167FC: D1ED0003 002E0503
	v_cmp_o_f32_e32 vcc, v0, v0                                // 000000016804: 7C8E0100
	s_nop 1                                                    // 000000016808: BF800001
	v_cndmask_b32_sdwa v0, v35, v14, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001680C: 00001CF9 05060623
	v_cmp_o_f32_e32 vcc, v1, v1                                // 000000016814: 7C8E0301
	s_nop 1                                                    // 000000016818: BF800001
	v_cndmask_b32_sdwa v1, v35, v13, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001681C: 00021AF9 05060623
	v_perm_b32 v2, v1, v0, s11                                 // 000000016824: D1ED0002 002E0101
	v_cmp_o_f32_e32 vcc, v6, v6                                // 00000001682C: 7C8E0D06
	s_nop 1                                                    // 000000016830: BF800001
	v_cndmask_b32_sdwa v0, v35, v12, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 000000016834: 000018F9 05060623
	v_cmp_o_f32_e32 vcc, v7, v7                                // 00000001683C: 7C8E0F07
	s_nop 1                                                    // 000000016840: BF800001
	v_cndmask_b32_sdwa v1, v35, v11, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 000000016844: 000216F9 05060623
	v_perm_b32 v1, v1, v0, s11                                 // 00000001684C: D1ED0001 002E0101
	v_cmp_o_f32_e32 vcc, v4, v4                                // 000000016854: 7C8E0904
	s_nop 1                                                    // 000000016858: BF800001
	v_cndmask_b32_sdwa v0, v35, v10, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001685C: 000014F9 05060623
	v_cmp_o_f32_e32 vcc, v5, v5                                // 000000016864: 7C8E0B05
	s_nop 1                                                    // 000000016868: BF800001
	v_cndmask_b32_sdwa v4, v35, v9, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001686C: 000812F9 05060623
	v_perm_b32 v0, v4, v0, s11                                 // 000000016874: D1ED0000 002E0104
	s_and_b64 s[0:1], s[0:1], s[2:3]                           // 00000001687C: 86800200
	v_cndmask_b32_e64 v4, v30, 0, s[0:1]                       // 000000016880: D1000004 0001011E
	v_lshl_add_u32 v4, v8, 1, v4                               // 000000016888: D1FD0004 04110308
	buffer_store_dwordx4 v[0:3], v4, s[4:7], 0 offen           // 000000016890: E07C1000 80010004
	s_endpgm                                                   // 000000016898: BF810000
		...
