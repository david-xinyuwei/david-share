
analysis/isa/module_gemm_a8w8_blockscale_bpreshuffle_20.hsaco:	file format elf64-amdgpu

Disassembly of section .text:

0000000000019200 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE>:
	s_load_dwordx4 s[12:15], s[0:1], 0x10                      // 000000019200: C00A0300 00000010
	s_load_dword s19, s[0:1], 0x40                             // 000000019208: C00204C0 00000040
	s_load_dwordx2 s[16:17], s[0:1], 0x80                      // 000000019210: C0060400 00000080
	s_load_dwordx4 s[4:7], s[0:1], 0x58                        // 000000019218: C00A0100 00000058
	s_load_dwordx4 s[8:11], s[0:1], 0x70                       // 000000019220: C00A0200 00000070
	s_getpc_b64 s[20:21]                                       // 000000019228: BE941C00
	s_add_u32 s20, s20, 0xffff45d8                             // 00000001922C: 8014FF14 FFFF45D8
	s_addc_u32 s21, s21, -1                                    // 000000019234: 8215FF15 FFFFFFFF
	s_load_dword s18, s[20:21], 0x0                            // 00000001923C: C002048A 00000000
	s_waitcnt lgkmcnt(0)                                       // 000000019244: BF8CC07F
	s_add_i32 s33, s12, -1                                     // 000000019248: 8121C10C
	s_cmp_lt_u32 s33, 64                                       // 00000001924C: BF0AC021
	s_mov_b32 s34, 0                                           // 000000019250: BEA20080
	s_cbranch_scc1 36                                          // 000000019254: BF850024 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xe8>
	s_add_i32 s3, s13, -1                                      // 000000019258: 8103C10D
	s_cmpk_lt_u32 s3, 0x100                                    // 00000001925C: B6030100
	s_mov_b32 s20, 0                                           // 000000019260: BE940080
	s_cbranch_scc1 113                                         // 000000019264: BF850071 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x22c>
	s_add_i32 s3, s12, 63                                      // 000000019268: 8103BF0C
	s_ashr_i32 s20, s3, 31                                     // 00000001926C: 90149F03
	s_lshr_b32 s20, s20, 26                                    // 000000019270: 8F149A14
	s_add_i32 s3, s3, s20                                      // 000000019274: 81031403
	s_ashr_i32 s21, s3, 6                                      // 000000019278: 90158603
	s_add_i32 s3, s13, 0xff                                    // 00000001927C: 8103FF0D 000000FF
	s_ashr_i32 s20, s3, 31                                     // 000000019284: 90149F03
	s_lshr_b32 s20, s20, 24                                    // 000000019288: 8F149814
	s_add_i32 s3, s3, s20                                      // 00000001928C: 81031403
	s_ashr_i32 s20, s3, 8                                      // 000000019290: 90148803
	s_mul_i32 s3, s20, s21                                     // 000000019294: 92031514
	s_add_i32 s23, s3, 7                                       // 000000019298: 81178703
	s_ashr_i32 s22, s23, 31                                    // 00000001929C: 90169F17
	s_lshr_b32 s22, s22, 29                                    // 0000000192A0: 8F169D16
	s_add_i32 s23, s23, s22                                    // 0000000192A4: 81171617
	s_ashr_i32 s22, s23, 3                                     // 0000000192A8: 90168317
	s_and_b32 s23, s23, -8                                     // 0000000192AC: 8617C817
	s_sub_i32 s23, s3, s23                                     // 0000000192B0: 81971703
	s_add_i32 s23, s23, 8                                      // 0000000192B4: 81178817
	s_ashr_i32 s3, s2, 31                                      // 0000000192B8: 90039F02
	s_lshr_b32 s3, s3, 29                                      // 0000000192BC: 8F039D03
	s_add_i32 s26, s2, s3                                      // 0000000192C0: 811A0302
	s_and_b32 s3, s26, -8                                      // 0000000192C4: 8603C81A
	s_sub_i32 s25, s2, s3                                      // 0000000192C8: 81990302
	s_cmp_gt_i32 s25, s23                                      // 0000000192CC: BF021719
	s_cbranch_scc1 7                                           // 0000000192D0: BF850007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xf0>
	s_mul_i32 s24, s22, s25                                    // 0000000192D4: 92181916
	s_mov_b64 vcc, exec                                        // 0000000192D8: BEEA017E
	s_ashr_i32 s2, s26, 3                                      // 0000000192DC: 9002831A
	s_cbranch_execz 5                                          // 0000000192E0: BF880005 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xf8>
	s_branch 7                                                 // 0000000192E4: BF820007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x104>
	s_mov_b32 s3, 0                                            // 0000000192E8: BE830080
	s_branch 81                                                // 0000000192EC: BF820051 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x234>
	s_mov_b64 vcc, 0                                           // 0000000192F0: BEEA0180
	s_ashr_i32 s2, s26, 3                                      // 0000000192F4: 9002831A
	s_add_i32 s3, s22, -1                                      // 0000000192F8: 8103C116
	s_mul_i32 s3, s3, s25                                      // 0000000192FC: 92031903
	s_add_i32 s24, s23, s3                                     // 000000019300: 81180317
	s_abs_i32 s25, s20                                         // 000000019304: BE993014
	v_cvt_f32_u32_e32 v1, s25                                  // 000000019308: 7E020C19
	v_rcp_iflag_f32_e32 v1, v1                                 // 00000001930C: 7E024701
	s_add_i32 s22, s24, s2                                     // 000000019310: 81160218
	s_xor_b32 s2, s22, s20                                     // 000000019314: 88021416
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 000000019318: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 000000019320: 7E020F01
	s_abs_i32 s23, s22                                         // 000000019324: BE973016
	s_sub_i32 s24, 0, s25                                      // 000000019328: 81981980
	s_ashr_i32 s3, s2, 31                                      // 00000001932C: 90039F02
	v_readfirstlane_b32 s2, v1                                 // 000000019330: 7E040501
	s_mul_i32 s24, s24, s2                                     // 000000019334: 92180218
	s_mul_hi_u32 s24, s2, s24                                  // 000000019338: 96181802
	s_add_i32 s2, s2, s24                                      // 00000001933C: 81021802
	s_mul_hi_u32 s2, s23, s2                                   // 000000019340: 96020217
	s_mul_i32 s24, s2, s25                                     // 000000019344: 92181902
	s_add_i32 s26, s2, 1                                       // 000000019348: 811A8102
	s_sub_i32 s23, s23, s24                                    // 00000001934C: 81971817
	s_sub_i32 s24, s23, s25                                    // 000000019350: 81981917
	s_cmp_ge_u32 s23, s25                                      // 000000019354: BF091917
	s_cselect_b32 s2, s26, s2                                  // 000000019358: 8502021A
	s_cselect_b32 s24, s24, s23                                // 00000001935C: 85181718
	s_add_i32 s23, s2, 1                                       // 000000019360: 81178102
	s_cmp_ge_u32 s24, s25                                      // 000000019364: BF091918
	s_cselect_b32 s23, s23, s2                                 // 000000019368: 85170217
	s_lshr_b32 s2, s21, 30                                     // 00000001936C: 8F029E15
	s_xor_b32 s23, s23, s3                                     // 000000019370: 88170317
	s_add_i32 s2, s21, s2                                      // 000000019374: 81020215
	s_sub_i32 s3, s23, s3                                      // 000000019378: 81830317
	s_mul_i32 s23, s3, s20                                     // 00000001937C: 92171403
	s_sub_i32 s23, s22, s23                                    // 000000019380: 81971716
	s_and_b32 s22, s2, -4                                      // 000000019384: 8616C402
	s_sub_i32 s2, s21, s22                                     // 000000019388: 81821615
	s_cmp_ge_i32 s3, s22                                       // 00000001938C: BF031603
	s_cselect_b32 s22, s2, 4                                   // 000000019390: 85168402
	s_ashr_i32 s2, s3, 31                                      // 000000019394: 90029F03
	s_lshr_b32 s2, s2, 30                                      // 000000019398: 8F029E02
	s_abs_i32 s25, s22                                         // 00000001939C: BE993016
	v_cvt_f32_u32_e32 v1, s25                                  // 0000000193A0: 7E020C19
	s_add_i32 s2, s3, s2                                       // 0000000193A4: 81020203
	s_and_b32 s2, s2, -4                                       // 0000000193A8: 8602C402
	s_sub_i32 s2, s3, s2                                       // 0000000193AC: 81820203
	v_rcp_iflag_f32_e32 v1, v1                                 // 0000000193B0: 7E024701
	s_mul_i32 s21, s2, s20                                     // 0000000193B4: 92151402
	s_add_i32 s21, s21, s23                                    // 0000000193B8: 81151715
	s_xor_b32 s20, s21, s22                                    // 0000000193BC: 88141615
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 0000000193C0: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 0000000193C8: 7E020F01
	s_ashr_i32 s20, s20, 31                                    // 0000000193CC: 90149F14
	s_abs_i32 s24, s21                                         // 0000000193D0: BE983015
	s_sub_i32 s26, 0, s25                                      // 0000000193D4: 819A1980
	v_readfirstlane_b32 s23, v1                                // 0000000193D8: 7E2E0501
	s_mul_i32 s26, s26, s23                                    // 0000000193DC: 921A171A
	s_mul_hi_u32 s26, s23, s26                                 // 0000000193E0: 961A1A17
	s_add_i32 s23, s23, s26                                    // 0000000193E4: 81171A17
	s_mul_hi_u32 s23, s24, s23                                 // 0000000193E8: 96171718
	s_mul_i32 s26, s23, s25                                    // 0000000193EC: 921A1917
	s_sub_i32 s24, s24, s26                                    // 0000000193F0: 81981A18
	s_add_i32 s27, s23, 1                                      // 0000000193F4: 811B8117
	s_sub_i32 s26, s24, s25                                    // 0000000193F8: 819A1918
	s_cmp_ge_u32 s24, s25                                      // 0000000193FC: BF091918
	s_cselect_b32 s23, s27, s23                                // 000000019400: 8517171B
	s_cselect_b32 s26, s26, s24                                // 000000019404: 851A181A
	s_add_i32 s24, s23, 1                                      // 000000019408: 81188117
	s_cmp_ge_u32 s26, s25                                      // 00000001940C: BF09191A
	s_cselect_b32 s23, s24, s23                                // 000000019410: 85171718
	s_xor_b32 s23, s23, s20                                    // 000000019414: 88171417
	s_sub_i32 s20, s23, s20                                    // 000000019418: 81941417
	s_mul_i32 s22, s20, s22                                    // 00000001941C: 92161614
	s_sub_i32 s21, s21, s22                                    // 000000019420: 81951615
	s_add_i32 s3, s21, s3                                      // 000000019424: 81030315
	s_sub_i32 s2, s3, s2                                       // 000000019428: 81820203
	s_mov_b32 s3, s2                                           // 00000001942C: BE830002
	s_mov_b32 s2, s20                                          // 000000019430: BE820014
	s_add_i32 s20, s13, 15                                     // 000000019434: 81148F0D
	s_add_i32 s21, s14, 63                                     // 000000019438: 8115BF0E
	s_ashr_i32 s22, s21, 31                                    // 00000001943C: 90169F15
	s_lshr_b32 s22, s22, 26                                    // 000000019440: 8F169A16
	s_add_i32 s21, s21, s22                                    // 000000019444: 81151615
	s_ashr_i32 s44, s21, 6                                     // 000000019448: 902C8615
	s_ashr_i32 s21, s20, 31                                    // 00000001944C: 90159F14
	s_lshr_b32 s21, s21, 26                                    // 000000019450: 8F159A15
	s_add_i32 s20, s20, s21                                    // 000000019454: 81141514
	s_ashr_i32 s20, s20, 6                                     // 000000019458: 90148614
	s_lshl_b32 s35, s44, 12                                    // 00000001945C: 8E238C2C
	s_lshl_b32 s25, s44, 10                                    // 000000019460: 8E198A2C
	s_add_i32 s20, s20, -1                                     // 000000019464: 8114C114
	s_mul_i32 s20, s35, s20                                    // 000000019468: 92141423
	s_add_i32 s18, s18, -1                                     // 00000001946C: 8112C112
	s_mul_i32 s18, s18, s25                                    // 000000019470: 92121912
	s_add_i32 s20, s25, s20                                    // 000000019474: 81141419
	s_add_i32 s22, s20, s18                                    // 000000019478: 81161214
	s_add_i32 s18, s14, 0x7f                                   // 00000001947C: 8112FF0E 0000007F
	s_ashr_i32 s20, s18, 31                                    // 000000019484: 90149F12
	s_lshr_b32 s20, s20, 25                                    // 000000019488: 8F149914
	s_add_i32 s18, s18, s20                                    // 00000001948C: 81121412
	s_ashr_i32 s20, s18, 7                                     // 000000019490: 90148712
	s_add_i32 s18, s20, -1                                     // 000000019494: 8112C114
	s_mul_i32 s21, s18, s12                                    // 000000019498: 92150C12
	s_add_i32 s21, s33, s21                                    // 00000001949C: 81151521
	s_lshl_b32 s23, s21, 2                                     // 0000000194A0: 8E178215
	s_add_i32 s21, s13, 0x7f                                   // 0000000194A4: 8115FF0D 0000007F
	s_ashr_i32 s24, s21, 31                                    // 0000000194AC: 90189F15
	s_lshr_b32 s24, s24, 25                                    // 0000000194B0: 8F189918
	s_add_i32 s21, s21, s24                                    // 0000000194B4: 81151815
	s_ashr_i32 s21, s21, 7                                     // 0000000194B8: 90158715
	s_add_i32 s21, s21, -1                                     // 0000000194BC: 8115C115
	s_mul_i32 s21, s21, s20                                    // 0000000194C0: 92151415
	s_add_i32 s18, s18, s21                                    // 0000000194C4: 81121512
	s_lshl_b32 s18, s18, 2                                     // 0000000194C8: 8E128212
	s_lshl_b32 s21, s3, 6                                      // 0000000194CC: 8E158603
	v_and_b32_e32 v155, 7, v0                                  // 0000000194D0: 27360087
	v_lshrrev_b32_e32 v1, 2, v0                                // 0000000194D4: 20020082
	v_and_b32_e32 v17, 62, v1                                  // 0000000194D8: 262202BE
	v_add_u32_e32 v2, s21, v17                                 // 0000000194DC: 68042215
	v_lshlrev_b32_e32 v156, 4, v155                            // 0000000194E0: 25393684
	v_mul_lo_u32 v157, v2, s15                                 // 0000000194E4: D285009D 00001F02
	v_add_u32_e32 v19, v157, v156                              // 0000000194EC: 6827399D
	v_lshrrev_b32_e32 v15, 6, v0                               // 0000000194F0: 201E0086
	v_lshlrev_b32_e32 v2, 4, v0                                // 0000000194F4: 24040084
	v_and_b32_e32 v154, 0x3f0, v2                              // 0000000194F8: 273404FF 000003F0
	s_mul_i32 s24, s44, s2                                     // 000000019500: 9218022C
	v_mul_lo_u32 v2, s25, v15                                  // 000000019504: D2850002 00021E19
	v_or_b32_e32 v2, v2, v154                                  // 00000001950C: 28053502
	v_lshl_add_u32 v13, s24, 14, v2                            // 000000019510: D1FD000D 04091C18
	v_and_b32_e32 v11, 15, v0                                  // 000000019518: 2616008F
	v_or_b32_e32 v22, s21, v11                                 // 00000001951C: 282C1615
	s_lshl_b32 s21, s2, 1                                      // 000000019520: 8E158102
	s_mul_i32 s45, s21, s20                                    // 000000019524: 922D1415
	s_mul_i32 s24, s15, s33                                    // 000000019528: 9218210F
	s_add_i32 s26, s24, s14                                    // 00000001952C: 811A0E18
	s_and_b32 s25, s5, 0xffff                                  // 000000019530: 8619FF05 0000FFFF
	s_mov_b32 s27, 0x20000                                     // 000000019538: BE9B00FF 00020000
	s_mov_b32 s24, s4                                          // 000000019540: BE980004
	v_add_u32_e32 v23, s15, v19                                // 000000019544: 682E260F
	buffer_load_dwordx4 v[6:9], v19, s[24:27], 0 offen         // 000000019548: E05C1000 80060613
	buffer_load_dwordx4 v[2:5], v23, s[24:27], 0 offen         // 000000019550: E05C1000 80060217
	s_and_b32 s29, s7, 0xffff                                  // 000000019558: 861DFF07 0000FFFF
	s_mov_b32 s28, s6                                          // 000000019560: BE9C0006
	s_mov_b32 s30, s22                                         // 000000019564: BE9E0016
	s_mov_b32 s31, s27                                         // 000000019568: BE9F001B
	v_add_u32_e32 v14, s35, v13                                // 00000001956C: 681C1A23
	v_add_u32_e32 v10, s35, v14                                // 000000019570: 68141C23
	v_add_u32_e32 v12, s35, v10                                // 000000019574: 68181423
	buffer_load_dwordx4 v[74:77], v12, s[28:31], 0 offen       // 000000019578: E05C1000 80074A0C
	buffer_load_dwordx4 v[66:69], v12, s[28:31], 0 offen offset:1024// 000000019580: E05C1400 8007420C
	buffer_load_dwordx4 v[82:85], v10, s[28:31], 0 offen       // 000000019588: E05C1000 8007520A
	buffer_load_dwordx4 v[70:73], v10, s[28:31], 0 offen offset:1024// 000000019590: E05C1400 8007460A
	buffer_load_dwordx4 v[90:93], v14, s[28:31], 0 offen       // 000000019598: E05C1000 80075A0E
	buffer_load_dwordx4 v[78:81], v14, s[28:31], 0 offen offset:1024// 0000000195A0: E05C1400 80074E0E
	buffer_load_dwordx4 v[94:97], v13, s[28:31], 0 offen       // 0000000195A8: E05C1000 80075E0D
	buffer_load_dwordx4 v[86:89], v13, s[28:31], 0 offen offset:1024// 0000000195B0: E05C1400 8007560D
	s_add_i32 s30, s23, 4                                      // 0000000195B8: 811E8417
	s_and_b32 s41, s11, 0xffff                                 // 0000000195BC: 8629FF0B 0000FFFF
	s_mov_b32 s40, s10                                         // 0000000195C4: BEA8000A
	s_mov_b32 s42, s30                                         // 0000000195C8: BEAA001E
	s_mov_b32 s43, s27                                         // 0000000195CC: BEAB001B
	v_lshlrev_b32_e32 v12, 2, v22                              // 0000000195D0: 24182C82
	buffer_load_dword v18, v12, s[40:43], 0 offen              // 0000000195D4: E0501000 800A120C
	buffer_load_dword v16, v12, s[40:43], 0 offen offset:64    // 0000000195DC: E0501040 800A100C
	buffer_load_dword v14, v12, s[40:43], 0 offen offset:128   // 0000000195E4: E0501080 800A0E0C
	buffer_load_dword v10, v12, s[40:43], 0 offen offset:192   // 0000000195EC: E05010C0 800A0A0C
	s_add_i32 s18, s18, 4                                      // 0000000195F4: 81128412
	s_and_b32 s37, s17, 0xffff                                 // 0000000195F8: 8625FF11 0000FFFF
	s_mov_b32 s36, s16                                         // 000000019600: BEA40010
	s_mov_b32 s38, s18                                         // 000000019604: BEA60012
	s_mov_b32 s39, s27                                         // 000000019608: BEA7001B
	s_lshl_b32 s5, s45, 2                                      // 00000001960C: 8E05822D
	v_mov_b32_e32 v20, s5                                      // 000000019610: 7E280205
	s_add_i32 s5, s45, s20                                     // 000000019614: 8105142D
	s_lshl_b32 s5, s5, 2                                       // 000000019618: 8E058205
	v_mov_b32_e32 v21, s5                                      // 00000001961C: 7E2A0205
	buffer_load_dword v13, v20, s[36:39], 0 offen              // 000000019620: E0501000 80090D14
	buffer_load_dword v12, v21, s[36:39], 0 offen              // 000000019628: E0501000 80090C15
	s_load_dword s14, s[0:1], 0x28                             // 000000019630: C0020380 00000028
	v_and_b32_e32 v25, 6, v1                                   // 000000019638: 26320286
	v_xor_b32_e32 v158, v25, v155                              // 00000001963C: 2B3D3719
	v_lshlrev_b32_e32 v20, 7, v17                              // 000000019640: 24282287
	v_lshl_or_b32 v24, v158, 4, v20                            // 000000019644: D2000018 0451099E
	v_lshlrev_b32_e32 v26, 7, v11                              // 00000001964C: 24341687
	v_bfe_u32 v21, v0, 4, 2                                    // 000000019650: D1C80015 02090900
	v_xor_b32_e32 v20, v21, v155                               // 000000019658: 2A293715
	v_lshl_or_b32 v152, v20, 4, v26                            // 00000001965C: D2000098 04690914
	s_ashr_i32 s0, s19, 31                                     // 000000019664: 90009F13
	s_lshr_b32 s0, s0, 29                                      // 000000019668: 8F009D00
	s_add_i32 s19, s19, s0                                     // 00000001966C: 81130013
	s_ashr_i32 s5, s19, 3                                      // 000000019670: 90058313
	s_mov_b32 s23, s27                                         // 000000019674: BE97001B
	s_mov_b32 s0, s29                                          // 000000019678: BE80001D
	s_mov_b32 s29, s41                                         // 00000001967C: BE9D0029
	s_mov_b32 s19, s27                                         // 000000019680: BE93001B
	s_mov_b32 s17, s37                                         // 000000019684: BE910025
	s_or_b32 s7, s45, 1                                        // 000000019688: 8707812D
	s_waitcnt vmcnt(15)                                        // 00000001968C: BF8C0F7F
	ds_write_b128 v24, v[6:9]                                  // 000000019690: D9BE0000 00000618
	v_or_b32_e32 v6, 1, v25                                    // 000000019698: 280C3281
	v_xor_b32_e32 v7, v6, v155                                 // 00000001969C: 2A0F3706
	v_sub_u32_e32 v6, v7, v158                                 // 0000000196A0: 6A0D3D07
	v_lshl_add_u32 v6, v6, 4, v24                              // 0000000196A4: D1FD0006 04610906
	s_waitcnt vmcnt(14)                                        // 0000000196AC: BF8C0F7E
	ds_write_b128 v6, v[2:5] offset:128                        // 0000000196B0: D9BE0080 00000206
	s_waitcnt vmcnt(0)                                         // 0000000196B8: BF8C0F70
	v_pk_mul_f32 v[150:151], v[18:19], v[12:13] op_sel_hi:[0,1]// 0000000196BC: D3B14096 10021912
	v_pk_mul_f32 v[148:149], v[16:17], v[12:13] op_sel_hi:[0,1]// 0000000196C4: D3B14094 10021910
	v_pk_mul_f32 v[146:147], v[14:15], v[12:13] op_sel_hi:[0,1]// 0000000196CC: D3B14092 1002190E
	v_pk_mul_f32 v[144:145], v[10:11], v[12:13] op_sel_hi:[0,1]// 0000000196D4: D3B14090 1002190A
	v_sub_u32_e32 v2, v158, v7                                 // 0000000196DC: 6A040F9E
	v_lshl_add_u32 v171, v2, 4, v6                             // 0000000196E0: D1FD00AB 04190902
	s_movk_i32 s1, 0x80                                        // 0000000196E8: B0010080
	v_add_u32_e32 v5, 0x80, v23                                // 0000000196EC: 680A2EFF 00000080
	v_add_lshl_u32 v2, v22, s12, 2                             // 0000000196F4: D1FE0002 02081916
	buffer_load_dword v141, v2, s[40:43], 0 offen              // 0000000196FC: E0501000 800A8D02
	buffer_load_dword v140, v2, s[40:43], 0 offen offset:64    // 000000019704: E0501040 800A8C02
	buffer_load_dword v139, v2, s[40:43], 0 offen offset:128   // 00000001970C: E0501080 800A8B02
	buffer_load_dword v138, v2, s[40:43], 0 offen offset:192   // 000000019714: E05010C0 800A8A02
	s_lshl_b32 s11, s7, 2                                      // 00000001971C: 8E0B8207
	v_or_b32_e32 v2, 4, v21                                    // 000000019720: 28042A84
	v_xor_b32_e32 v2, v2, v155                                 // 000000019724: 2A053702
	v_sub_u32_e32 v2, v2, v20                                  // 000000019728: 6A042902
	v_mov_b32_e32 v3, s11                                      // 00000001972C: 7E06020B
	s_add_i32 s7, s7, s20                                      // 000000019730: 81071407
	s_lshl_b32 s7, s7, 2                                       // 000000019734: 8E078207
	v_mov_b32_e32 v4, s7                                       // 000000019738: 7E080207
	buffer_load_dword v143, v3, s[36:39], 0 offen              // 00000001973C: E0501000 80098F03
	buffer_load_dword v142, v4, s[36:39], 0 offen              // 000000019744: E0501000 80098E04
	buffer_load_dwordx4 v[102:105], v19, s[24:27], 0 offen offset:128// 00000001974C: E05C1080 80066613
	buffer_load_dwordx4 v[98:101], v5, s[24:27], 0 offen       // 000000019754: E05C1000 80066205
	s_waitcnt lgkmcnt(0)                                       // 00000001975C: BF8CC07F
	s_barrier                                                  // 000000019760: BF8A0000
	v_lshlrev_b32_e32 v2, 4, v2                                // 000000019764: 24040484
	v_add_u32_e32 v153, v152, v2                               // 000000019768: 69320598
	s_add_i32 s5, s5, -2                                       // 00000001976C: 8105C205
	v_or_b32_e32 v163, 1, v1                                   // 000000019770: 29460281
	v_sub_u32_e32 v2, v163, v17                                // 000000019774: 6A0423A3
	v_lshlrev_b32_e32 v3, 10, v15                              // 000000019778: 24061E8A
	v_lshl_or_b32 v3, s2, 14, v3                               // 00000001977C: D2000003 040D1C02
	v_or_b32_e32 v4, 0x3000, v3                                // 000000019784: 280806FF 00003000
	v_mul_lo_u32 v159, s44, v4                                 // 00000001978C: D285009F 0002082C
	v_or_b32_e32 v4, 0x2000, v3                                // 000000019794: 280806FF 00002000
	v_mul_lo_u32 v160, s44, v4                                 // 00000001979C: D28500A0 0002082C
	v_or_b32_e32 v4, 0x1000, v3                                // 0000000197A4: 280806FF 00001000
	v_mul_lo_u32 v161, s44, v4                                 // 0000000197AC: D28500A1 0002082C
	v_mul_lo_u32 v162, s44, v3                                 // 0000000197B4: D28500A2 0002062C
	v_lshlrev_b32_e32 v164, 7, v2                              // 0000000197BC: 25480487
	v_add_u32_e32 v165, -1, v2                                 // 0000000197C0: 694A04C1
	v_lshlrev_b32_e32 v166, 2, v11                             // 0000000197C4: 254C1682
	s_lshl_b32 s37, s3, 8                                      // 0000000197C8: 8E258803
	s_mul_i32 s7, s12, 12                                      // 0000000197CC: 92078C0C
	s_add_i32 s38, s37, s7                                     // 0000000197D0: 81260725
	s_lshl_b32 s7, s12, 3                                      // 0000000197D4: 8E07830C
	s_add_i32 s37, s37, s7                                     // 0000000197D8: 81250725
	s_or_b32 s11, s21, 1                                       // 0000000197DC: 870B8115
	s_mul_i32 s11, s20, s11                                    // 0000000197E0: 920B0B14
	s_lshl_b32 s11, s11, 2                                     // 0000000197E4: 8E0B820B
	s_mul_i32 s20, s2, s20                                     // 0000000197E8: 92141402
	s_lshl_b32 s36, s20, 3                                     // 0000000197EC: 8E248314
	s_mov_b32 s20, s6                                          // 0000000197F0: BE940006
	s_mov_b32 s21, s0                                          // 0000000197F4: BE950000
	s_mov_b32 s28, s10                                         // 0000000197F8: BE9C000A
	s_mov_b32 s4, 0                                            // 0000000197FC: BE840080
	v_mov_b32_e32 v167, s38                                    // 000000019800: 7F4E0226
	v_mov_b32_e32 v168, s37                                    // 000000019804: 7F500225
	v_add_u32_e32 v169, s15, v157                              // 000000019808: 69533A0F
	v_mov_b32_e32 v29, 0                                       // 00000001980C: 7E3A0280
	v_mov_b32_e32 v170, 0xffffff80                             // 000000019810: 7F5402FF FFFFFF80
	v_mov_b32_e32 v28, 0                                       // 000000019818: 7E380280
	v_mov_b32_e32 v27, 0                                       // 00000001981C: 7E360280
	v_mov_b32_e32 v26, 0                                       // 000000019820: 7E340280
	v_mov_b32_e32 v21, 0                                       // 000000019824: 7E2A0280
	v_mov_b32_e32 v20, 0                                       // 000000019828: 7E280280
	v_mov_b32_e32 v19, 0                                       // 00000001982C: 7E260280
	v_mov_b32_e32 v18, 0                                       // 000000019830: 7E240280
	v_mov_b32_e32 v13, 0                                       // 000000019834: 7E1A0280
	v_mov_b32_e32 v12, 0                                       // 000000019838: 7E180280
	v_mov_b32_e32 v11, 0                                       // 00000001983C: 7E160280
	v_mov_b32_e32 v10, 0                                       // 000000019840: 7E140280
	v_mov_b32_e32 v5, 0                                        // 000000019844: 7E0A0280
	v_mov_b32_e32 v4, 0                                        // 000000019848: 7E080280
	v_mov_b32_e32 v3, 0                                        // 00000001984C: 7E060280
	v_mov_b32_e32 v2, 0                                        // 000000019850: 7E040280
	v_mov_b32_e32 v33, 0                                       // 000000019854: 7E420280
	v_mov_b32_e32 v32, 0                                       // 000000019858: 7E400280
	v_mov_b32_e32 v31, 0                                       // 00000001985C: 7E3E0280
	v_mov_b32_e32 v30, 0                                       // 000000019860: 7E3C0280
	v_mov_b32_e32 v25, 0                                       // 000000019864: 7E320280
	v_mov_b32_e32 v24, 0                                       // 000000019868: 7E300280
	v_mov_b32_e32 v23, 0                                       // 00000001986C: 7E2E0280
	v_mov_b32_e32 v22, 0                                       // 000000019870: 7E2C0280
	v_mov_b32_e32 v17, 0                                       // 000000019874: 7E220280
	v_mov_b32_e32 v16, 0                                       // 000000019878: 7E200280
	v_mov_b32_e32 v15, 0                                       // 00000001987C: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000019880: 7E1C0280
	v_mov_b32_e32 v9, 0                                        // 000000019884: 7E120280
	v_mov_b32_e32 v8, 0                                        // 000000019888: 7E100280
	v_mov_b32_e32 v7, 0                                        // 00000001988C: 7E0E0280
	v_mov_b32_e32 v6, 0                                        // 000000019890: 7E0C0280
	v_mov_b32_e32 v37, 0                                       // 000000019894: 7E4A0280
	v_mov_b32_e32 v36, 0                                       // 000000019898: 7E480280
	v_mov_b32_e32 v35, 0                                       // 00000001989C: 7E460280
	v_mov_b32_e32 v34, 0                                       // 0000000198A0: 7E440280
	v_mov_b32_e32 v45, 0                                       // 0000000198A4: 7E5A0280
	v_mov_b32_e32 v44, 0                                       // 0000000198A8: 7E580280
	v_mov_b32_e32 v43, 0                                       // 0000000198AC: 7E560280
	v_mov_b32_e32 v42, 0                                       // 0000000198B0: 7E540280
	v_mov_b32_e32 v53, 0                                       // 0000000198B4: 7E6A0280
	v_mov_b32_e32 v52, 0                                       // 0000000198B8: 7E680280
	v_mov_b32_e32 v51, 0                                       // 0000000198BC: 7E660280
	v_mov_b32_e32 v50, 0                                       // 0000000198C0: 7E640280
	v_mov_b32_e32 v61, 0                                       // 0000000198C4: 7E7A0280
	v_mov_b32_e32 v60, 0                                       // 0000000198C8: 7E780280
	v_mov_b32_e32 v59, 0                                       // 0000000198CC: 7E760280
	v_mov_b32_e32 v58, 0                                       // 0000000198D0: 7E740280
	v_mov_b32_e32 v41, 0                                       // 0000000198D4: 7E520280
	v_mov_b32_e32 v40, 0                                       // 0000000198D8: 7E500280
	v_mov_b32_e32 v39, 0                                       // 0000000198DC: 7E4E0280
	v_mov_b32_e32 v38, 0                                       // 0000000198E0: 7E4C0280
	v_mov_b32_e32 v49, 0                                       // 0000000198E4: 7E620280
	v_mov_b32_e32 v48, 0                                       // 0000000198E8: 7E600280
	v_mov_b32_e32 v47, 0                                       // 0000000198EC: 7E5E0280
	v_mov_b32_e32 v46, 0                                       // 0000000198F0: 7E5C0280
	v_mov_b32_e32 v57, 0                                       // 0000000198F4: 7E720280
	v_mov_b32_e32 v56, 0                                       // 0000000198F8: 7E700280
	v_mov_b32_e32 v55, 0                                       // 0000000198FC: 7E6E0280
	v_mov_b32_e32 v54, 0                                       // 000000019900: 7E6C0280
	ds_read_b128 v[134:137], v152                              // 000000019904: D9FE0000 86000098
	ds_read_b128 v[126:129], v152 offset:2048                  // 00000001990C: D9FE0800 7E000098
	ds_read_b128 v[130:133], v153                              // 000000019914: D9FE0000 82000099
	ds_read_b128 v[122:125], v153 offset:2048                  // 00000001991C: D9FE0800 7A000099
	ds_read_b128 v[118:121], v152 offset:4096                  // 000000019924: D9FE1000 76000098
	ds_read_b128 v[110:113], v152 offset:6144                  // 00000001992C: D9FE1800 6E000098
	ds_read_b128 v[114:117], v153 offset:4096                  // 000000019934: D9FE1000 72000099
	ds_read_b128 v[106:109], v153 offset:6144                  // 00000001993C: D9FE1800 6A000099
	v_mov_b32_e32 v65, 0                                       // 000000019944: 7E820280
	v_mov_b32_e32 v64, 0                                       // 000000019948: 7E800280
	v_mov_b32_e32 v63, 0                                       // 00000001994C: 7E7E0280
	v_mov_b32_e32 v62, 0                                       // 000000019950: 7E7C0280
	s_waitcnt vmcnt(9) lgkmcnt(7)                              // 000000019954: BF8C0779
	v_mfma_f32_16x16x32_fp8_fp8 v[180:183], v[94:95], v[134:135], 0// 000000019958: D3F300B4 02030D5E
	v_mfma_f32_16x16x32_fp8_fp8 v[176:179], v[90:91], v[134:135], 0// 000000019960: D3F300B0 02030D5A
	v_mfma_f32_16x16x32_fp8_fp8 v[232:235], v[82:83], v[134:135], 0// 000000019968: D3F300E8 02030D52
	v_mfma_f32_16x16x32_fp8_fp8 v[228:231], v[74:75], v[134:135], 0// 000000019970: D3F300E4 02030D4A
	s_waitcnt lgkmcnt(5)                                       // 000000019978: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[224:227], v[94:95], v[126:127], 0// 00000001997C: D3F300E0 0202FD5E
	v_mfma_f32_16x16x32_fp8_fp8 v[220:223], v[90:91], v[126:127], 0// 000000019984: D3F300DC 0202FD5A
	v_mfma_f32_16x16x32_fp8_fp8 v[184:187], v[82:83], v[126:127], 0// 00000001998C: D3F300B8 0202FD52
	v_mfma_f32_16x16x32_fp8_fp8 v[196:199], v[74:75], v[126:127], 0// 000000019994: D3F300C4 0202FD4A
	s_waitcnt lgkmcnt(3)                                       // 00000001999C: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[192:195], v[94:95], v[118:119], 0// 0000000199A0: D3F300C0 0202ED5E
	v_mfma_f32_16x16x32_fp8_fp8 v[216:219], v[90:91], v[118:119], 0// 0000000199A8: D3F300D8 0202ED5A
	v_mfma_f32_16x16x32_fp8_fp8 v[212:215], v[82:83], v[118:119], 0// 0000000199B0: D3F300D4 0202ED52
	v_mfma_f32_16x16x32_fp8_fp8 v[208:211], v[74:75], v[118:119], 0// 0000000199B8: D3F300D0 0202ED4A
	s_waitcnt lgkmcnt(1)                                       // 0000000199C0: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[204:207], v[94:95], v[110:111], 0// 0000000199C4: D3F300CC 0202DD5E
	v_mfma_f32_16x16x32_fp8_fp8 v[200:203], v[90:91], v[110:111], 0// 0000000199CC: D3F300C8 0202DD5A
	v_mfma_f32_16x16x32_fp8_fp8 v[172:175], v[82:83], v[110:111], 0// 0000000199D4: D3F300AC 0202DD52
	v_mfma_f32_16x16x32_fp8_fp8 v[188:191], v[74:75], v[110:111], 0// 0000000199DC: D3F300BC 0202DD4A
	v_mfma_f32_16x16x32_fp8_fp8 v[180:183], v[96:97], v[136:137], v[180:183]// 0000000199E4: D3F300B4 06D31160
	v_mfma_f32_16x16x32_fp8_fp8 v[176:179], v[92:93], v[136:137], v[176:179]// 0000000199EC: D3F300B0 06C3115C
	v_mfma_f32_16x16x32_fp8_fp8 v[232:235], v[84:85], v[136:137], v[232:235]// 0000000199F4: D3F300E8 07A31154
	v_mfma_f32_16x16x32_fp8_fp8 v[228:231], v[76:77], v[136:137], v[228:231]// 0000000199FC: D3F300E4 0793114C
	v_mfma_f32_16x16x32_fp8_fp8 v[224:227], v[96:97], v[128:129], v[224:227]// 000000019A04: D3F300E0 07830160
	v_mfma_f32_16x16x32_fp8_fp8 v[220:223], v[92:93], v[128:129], v[220:223]// 000000019A0C: D3F300DC 0773015C
	v_mfma_f32_16x16x32_fp8_fp8 v[184:187], v[84:85], v[128:129], v[184:187]// 000000019A14: D3F300B8 06E30154
	v_mfma_f32_16x16x32_fp8_fp8 v[196:199], v[76:77], v[128:129], v[196:199]// 000000019A1C: D3F300C4 0713014C
	v_mfma_f32_16x16x32_fp8_fp8 v[192:195], v[96:97], v[120:121], v[192:195]// 000000019A24: D3F300C0 0702F160
	v_mfma_f32_16x16x32_fp8_fp8 v[216:219], v[92:93], v[120:121], v[216:219]// 000000019A2C: D3F300D8 0762F15C
	v_mfma_f32_16x16x32_fp8_fp8 v[212:215], v[84:85], v[120:121], v[212:215]// 000000019A34: D3F300D4 0752F154
	v_mfma_f32_16x16x32_fp8_fp8 v[208:211], v[76:77], v[120:121], v[208:211]// 000000019A3C: D3F300D0 0742F14C
	v_mfma_f32_16x16x32_fp8_fp8 v[204:207], v[96:97], v[112:113], v[204:207]// 000000019A44: D3F300CC 0732E160
	v_mfma_f32_16x16x32_fp8_fp8 v[200:203], v[92:93], v[112:113], v[200:203]// 000000019A4C: D3F300C8 0722E15C
	v_mfma_f32_16x16x32_fp8_fp8 v[172:175], v[84:85], v[112:113], v[172:175]// 000000019A54: D3F300AC 06B2E154
	v_mfma_f32_16x16x32_fp8_fp8 v[188:191], v[76:77], v[112:113], v[188:191]// 000000019A5C: D3F300BC 06F2E14C
	s_waitcnt vmcnt(8)                                         // 000000019A64: BF8C0F78
	v_mfma_f32_16x16x32_fp8_fp8 v[180:183], v[86:87], v[130:131], v[180:183]// 000000019A68: D3F300B4 06D30556
	v_mfma_f32_16x16x32_fp8_fp8 v[176:179], v[78:79], v[130:131], v[176:179]// 000000019A70: D3F300B0 06C3054E
	v_mfma_f32_16x16x32_fp8_fp8 v[134:137], v[70:71], v[130:131], v[232:235]// 000000019A78: D3F30086 07A30546
	v_mfma_f32_16x16x32_fp8_fp8 v[118:121], v[66:67], v[130:131], v[228:231]// 000000019A80: D3F30076 07930542
	v_mfma_f32_16x16x32_fp8_fp8 v[110:113], v[86:87], v[122:123], v[224:227]// 000000019A88: D3F3006E 0782F556
	v_mfma_f32_16x16x32_fp8_fp8 v[126:129], v[78:79], v[122:123], v[220:223]// 000000019A90: D3F3007E 0772F54E
	v_mfma_f32_16x16x32_fp8_fp8 v[184:187], v[70:71], v[122:123], v[184:187]// 000000019A98: D3F300B8 06E2F546
	v_mfma_f32_16x16x32_fp8_fp8 v[196:199], v[66:67], v[122:123], v[196:199]// 000000019AA0: D3F300C4 0712F542
	s_waitcnt lgkmcnt(1)                                       // 000000019AA8: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[192:195], v[86:87], v[114:115], v[192:195]// 000000019AAC: D3F300C0 0702E556
	v_mfma_f32_16x16x32_fp8_fp8 v[220:223], v[78:79], v[114:115], v[216:219]// 000000019AB4: D3F300DC 0762E54E
	v_mfma_f32_16x16x32_fp8_fp8 v[94:97], v[70:71], v[114:115], v[212:215]// 000000019ABC: D3F3005E 0752E546
	v_mfma_f32_16x16x32_fp8_fp8 v[90:93], v[66:67], v[114:115], v[208:211]// 000000019AC4: D3F3005A 0742E542
	s_waitcnt lgkmcnt(0)                                       // 000000019ACC: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[82:85], v[86:87], v[106:107], v[204:207]// 000000019AD0: D3F30052 0732D556
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[78:79], v[106:107], v[200:203]// 000000019AD8: D3F3004A 0722D54E
	v_mfma_f32_16x16x32_fp8_fp8 v[172:175], v[70:71], v[106:107], v[172:175]// 000000019AE0: D3F300AC 06B2D546
	v_mfma_f32_16x16x32_fp8_fp8 v[232:235], v[66:67], v[106:107], v[188:191]// 000000019AE8: D3F300E8 06F2D542
	v_mfma_f32_16x16x32_fp8_fp8 v[228:231], v[88:89], v[132:133], v[180:183]// 000000019AF0: D3F300E4 06D30958
	v_mfma_f32_16x16x32_fp8_fp8 v[224:227], v[80:81], v[132:133], v[176:179]// 000000019AF8: D3F300E0 06C30950
	v_add_u32_e32 v70, v154, v162                              // 000000019B00: 688D459A
	v_add_u32_e32 v236, v156, v157                             // 000000019B04: 69D93B9C
	v_add_u32_e32 v87, v154, v161                              // 000000019B08: 68AF439A
	v_mfma_f32_16x16x32_fp8_fp8 v[216:219], v[72:73], v[132:133], v[134:137]// 000000019B0C: D3F300D8 061B0948
	v_add_u32_e32 v79, v154, v160                              // 000000019B14: 689F419A
	v_add_u32_e32 v78, v154, v159                              // 000000019B18: 689D3F9A
	v_ashrrev_i32_e32 v67, 31, v163                            // 000000019B1C: 2287469F
	v_mfma_f32_16x16x32_fp8_fp8 v[212:215], v[68:69], v[132:133], v[118:121]// 000000019B20: D3F300D4 05DB0944
	v_add_u32_e32 v66, -1, v163                                // 000000019B28: 688546C1
	s_nop 1                                                    // 000000019B2C: BF800001
	v_add_u32_e32 v118, v156, v169                             // 000000019B30: 68ED539C
	buffer_load_dwordx4 v[188:191], v70, s[20:23], 0 offen offset:2048// 000000019B34: E05C1800 8005BC46
	v_mfma_f32_16x16x32_fp8_fp8 v[208:211], v[88:89], v[124:125], v[110:113]// 000000019B3C: D3F300D0 05BAF958
	buffer_load_dwordx4 v[176:179], v79, s[20:23], 0 offen offset:2048// 000000019B44: E05C1800 8005B04F
	buffer_load_dwordx4 v[120:123], v78, s[20:23], 0 offen offset:2048// 000000019B4C: E05C1800 8005784E
	s_nop 0                                                    // 000000019B54: BF800000
	buffer_load_dwordx4 v[110:113], v78, s[20:23], 0 offen offset:3072// 000000019B58: E05C1C00 80056E4E
	v_mfma_f32_16x16x32_fp8_fp8 v[204:207], v[80:81], v[124:125], v[126:129]// 000000019B60: D3F300CC 05FAF950
	buffer_load_dwordx4 v[132:135], v79, s[20:23], 0 offen offset:3072// 000000019B68: E05C1C00 8005844F
	buffer_load_dwordx4 v[180:183], v87, s[20:23], 0 offen offset:2048// 000000019B70: E05C1800 8005B457
	s_nop 0                                                    // 000000019B78: BF800000
	buffer_load_dwordx4 v[128:131], v87, s[20:23], 0 offen offset:3072// 000000019B7C: E05C1C00 80058057
	v_mfma_f32_16x16x32_fp8_fp8 v[200:203], v[72:73], v[124:125], v[184:187]// 000000019B84: D3F300C8 06E2F948
	s_nop 2                                                    // 000000019B8C: BF800002
	buffer_load_dwordx4 v[184:187], v70, s[20:23], 0 offen offset:3072// 000000019B90: E05C1C00 8005B846
	v_add_u32_e32 v86, 0x1000, v70                             // 000000019B98: 68AC8CFF 00001000
	s_waitcnt lgkmcnt(0)                                       // 000000019BA0: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[196:199], v[68:69], v[124:125], v[196:199]// 000000019BA4: D3F300C4 0712F944
	s_barrier                                                  // 000000019BAC: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[192:195], v[88:89], v[116:117], v[192:195]// 000000019BB0: D3F300C0 0702E958
	s_waitcnt vmcnt(9)                                         // 000000019BB8: BF8C0F79
	ds_write_b128 v171, v[102:105]                             // 000000019BBC: D9BE0000 000066AB
	v_lshrrev_b32_e32 v70, 29, v67                             // 000000019BC4: 208C869D
	v_ashrrev_i32_e32 v67, 31, v66                             // 000000019BC8: 2286849F
	v_mfma_f32_16x16x32_fp8_fp8 v[124:127], v[80:81], v[116:117], v[220:223]// 000000019BCC: D3F3007C 0772E950
	s_nop 2                                                    // 000000019BD4: BF800002
	buffer_load_dwordx4 v[220:223], v236, s[24:27], 0 offen offset:256// 000000019BD8: E05C1100 8006DCEC
	buffer_load_dwordx4 v[102:105], v118, s[24:27], 0 offen offset:256// 000000019BE0: E05C1100 80066676
	v_add_u32_e32 v70, v163, v70                               // 000000019BE8: 688C8DA3
	v_mfma_f32_16x16x32_fp8_fp8 v[94:97], v[72:73], v[116:117], v[94:97]// 000000019BEC: D3F3005E 057AE948
	v_lshrrev_b32_e32 v67, 29, v67                             // 000000019BF4: 2086869D
	v_and_b32_e32 v70, -8, v70                                 // 000000019BF8: 268C8CC8
	v_add_u32_e32 v67, v66, v67                                // 000000019BFC: 68868742
	v_mfma_f32_16x16x32_fp8_fp8 v[90:93], v[68:69], v[116:117], v[90:93]// 000000019C00: D3F3005A 056AE944
	v_sub_u32_e32 v70, v163, v70                               // 000000019C08: 6A8C8DA3
	v_and_b32_e32 v67, -8, v67                                 // 000000019C0C: 268686C8
	v_xor_b32_e32 v115, v70, v155                              // 000000019C10: 2AE73746
	v_mfma_f32_16x16x32_fp8_fp8 v[82:85], v[88:89], v[108:109], v[82:85]// 000000019C14: D3F30052 054AD958
	v_sub_u32_e32 v67, v66, v67                                // 000000019C1C: 6A868742
	v_sub_u32_e32 v66, v115, v158                              // 000000019C20: 6A853D73
	v_xor_b32_e32 v158, v67, v155                              // 000000019C24: 2B3D3743
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[80:81], v[108:109], v[74:77]// 000000019C28: D3F3004A 052AD950
	v_lshlrev_b32_e32 v66, 4, v66                              // 000000019C30: 24848484
	v_sub_u32_e32 v67, v158, v115                              // 000000019C34: 6A86E79E
	v_add3_u32 v66, v171, v164, v66                            // 000000019C38: D1FF0042 050B49AB
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[72:73], v[108:109], v[172:175]// 000000019C40: D3F30046 06B2D948
	s_nop 2                                                    // 000000019C48: BF800002
	v_lshl_add_u32 v172, v67, 4, v170                          // 000000019C4C: D1FD00AC 06A90943
	s_waitcnt vmcnt(10)                                        // 000000019C54: BF8C0F7A
	ds_write_b128 v66, v[98:101]                               // 000000019C58: D9BE0000 00006242
	v_add_u32_e32 v114, v66, v172                              // 000000019C60: 68E55942
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[68:69], v[108:109], v[232:235]// 000000019C64: D3F30042 07A2D944
	v_fmac_f32_e32 v62, v228, v151                             // 000000019C6C: 767D2FE4
	v_fmac_f32_e32 v63, v229, v151                             // 000000019C70: 767F2FE5
	v_fmac_f32_e32 v64, v230, v151                             // 000000019C74: 76812FE6
	v_fmac_f32_e32 v65, v231, v151                             // 000000019C78: 76832FE7
	v_fmac_f32_e32 v54, v224, v151                             // 000000019C7C: 766D2FE0
	v_fmac_f32_e32 v55, v225, v151                             // 000000019C80: 766F2FE1
	v_fmac_f32_e32 v56, v226, v151                             // 000000019C84: 76712FE2
	v_fmac_f32_e32 v57, v227, v151                             // 000000019C88: 76732FE3
	v_fmac_f32_e32 v46, v216, v150                             // 000000019C8C: 765D2DD8
	v_fmac_f32_e32 v47, v217, v150                             // 000000019C90: 765F2DD9
	v_fmac_f32_e32 v48, v218, v150                             // 000000019C94: 76612DDA
	v_fmac_f32_e32 v49, v219, v150                             // 000000019C98: 76632DDB
	v_fmac_f32_e32 v38, v212, v150                             // 000000019C9C: 764D2DD4
	v_fmac_f32_e32 v39, v213, v150                             // 000000019CA0: 764F2DD5
	v_fmac_f32_e32 v40, v214, v150                             // 000000019CA4: 76512DD6
	v_fmac_f32_e32 v41, v215, v150                             // 000000019CA8: 76532DD7
	v_fmac_f32_e32 v58, v208, v149                             // 000000019CAC: 76752BD0
	v_fmac_f32_e32 v59, v209, v149                             // 000000019CB0: 76772BD1
	v_fmac_f32_e32 v60, v210, v149                             // 000000019CB4: 76792BD2
	v_fmac_f32_e32 v61, v211, v149                             // 000000019CB8: 767B2BD3
	v_fmac_f32_e32 v50, v204, v149                             // 000000019CBC: 76652BCC
	v_fmac_f32_e32 v51, v205, v149                             // 000000019CC0: 76672BCD
	v_fmac_f32_e32 v52, v206, v149                             // 000000019CC4: 76692BCE
	v_fmac_f32_e32 v53, v207, v149                             // 000000019CC8: 766B2BCF
	v_fmac_f32_e32 v42, v200, v148                             // 000000019CCC: 765529C8
	v_fmac_f32_e32 v43, v201, v148                             // 000000019CD0: 765729C9
	v_fmac_f32_e32 v44, v202, v148                             // 000000019CD4: 765929CA
	v_fmac_f32_e32 v45, v203, v148                             // 000000019CD8: 765B29CB
	v_fmac_f32_e32 v34, v196, v148                             // 000000019CDC: 764529C4
	v_fmac_f32_e32 v35, v197, v148                             // 000000019CE0: 764729C5
	v_fmac_f32_e32 v36, v198, v148                             // 000000019CE4: 764929C6
	v_fmac_f32_e32 v37, v199, v148                             // 000000019CE8: 764B29C7
	v_fmac_f32_e32 v6, v192, v147                              // 000000019CEC: 760D27C0
	v_fmac_f32_e32 v7, v193, v147                              // 000000019CF0: 760F27C1
	v_fmac_f32_e32 v8, v194, v147                              // 000000019CF4: 761127C2
	v_fmac_f32_e32 v9, v195, v147                              // 000000019CF8: 761327C3
	v_fmac_f32_e32 v14, v124, v147                             // 000000019CFC: 761D277C
	v_fmac_f32_e32 v15, v125, v147                             // 000000019D00: 761F277D
	v_fmac_f32_e32 v16, v126, v147                             // 000000019D04: 7621277E
	v_fmac_f32_e32 v17, v127, v147                             // 000000019D08: 7623277F
	v_fmac_f32_e32 v22, v94, v146                              // 000000019D0C: 762D255E
	v_fmac_f32_e32 v23, v95, v146                              // 000000019D10: 762F255F
	v_fmac_f32_e32 v24, v96, v146                              // 000000019D14: 76312560
	v_fmac_f32_e32 v25, v97, v146                              // 000000019D18: 76332561
	v_fmac_f32_e32 v30, v90, v146                              // 000000019D1C: 763D255A
	v_fmac_f32_e32 v31, v91, v146                              // 000000019D20: 763F255B
	v_fmac_f32_e32 v32, v92, v146                              // 000000019D24: 7641255C
	v_fmac_f32_e32 v33, v93, v146                              // 000000019D28: 7643255D
	v_fmac_f32_e32 v2, v82, v145                               // 000000019D2C: 76052352
	v_fmac_f32_e32 v3, v83, v145                               // 000000019D30: 76072353
	v_fmac_f32_e32 v4, v84, v145                               // 000000019D34: 76092354
	v_fmac_f32_e32 v5, v85, v145                               // 000000019D38: 760B2355
	v_fmac_f32_e32 v10, v74, v145                              // 000000019D3C: 7615234A
	v_fmac_f32_e32 v11, v75, v145                              // 000000019D40: 7617234B
	v_fmac_f32_e32 v12, v76, v145                              // 000000019D44: 7619234C
	v_fmac_f32_e32 v13, v77, v145                              // 000000019D48: 761B234D
	v_fmac_f32_e32 v18, v70, v144                              // 000000019D4C: 76252146
	v_fmac_f32_e32 v19, v71, v144                              // 000000019D50: 76272147
	v_fmac_f32_e32 v20, v72, v144                              // 000000019D54: 76292148
	v_fmac_f32_e32 v21, v73, v144                              // 000000019D58: 762B2149
	v_fmac_f32_e32 v26, v66, v144                              // 000000019D5C: 76352142
	v_fmac_f32_e32 v27, v67, v144                              // 000000019D60: 76372143
	v_fmac_f32_e32 v28, v68, v144                              // 000000019D64: 76392144
	v_fmac_f32_e32 v29, v69, v144                              // 000000019D68: 763B2145
	s_waitcnt lgkmcnt(0)                                       // 000000019D6C: BF8CC07F
	s_barrier                                                  // 000000019D70: BF8A0000
	ds_read_b128 v[70:73], v152                                // 000000019D74: D9FE0000 46000098
	ds_read_b128 v[66:69], v153                                // 000000019D7C: D9FE0000 42000099
	ds_read_b128 v[212:215], v152 offset:2048                  // 000000019D84: D9FE0800 D4000098
	ds_read_b128 v[196:199], v153 offset:2048                  // 000000019D8C: D9FE0800 C4000099
	ds_read_b128 v[192:195], v152 offset:4096                  // 000000019D94: D9FE1000 C0000098
	ds_read_b128 v[146:149], v153 offset:4096                  // 000000019D9C: D9FE1000 92000099
	ds_read_b128 v[124:127], v152 offset:6144                  // 000000019DA4: D9FE1800 7C000098
	ds_read_b128 v[106:109], v153 offset:6144                  // 000000019DAC: D9FE1800 6A000099
	s_waitcnt vmcnt(9) lgkmcnt(7)                              // 000000019DB4: BF8C0779
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[188:189], v[70:71], 0// 000000019DB8: D3F3004A 02028DBC
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[190:191], v[72:73], v[74:77]// 000000019DC0: D3F3004A 052A91BE
	s_waitcnt vmcnt(2) lgkmcnt(6)                              // 000000019DC8: BF8C0672
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[184:185], v[66:67], v[74:77]// 000000019DCC: D3F3004A 052A85B8
	v_mfma_f32_16x16x32_fp8_fp8 v[200:203], v[186:187], v[68:69], v[74:77]// 000000019DD4: D3F300C8 052A89BA
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[180:181], v[70:71], 0// 000000019DDC: D3F3004A 02028DB4
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[182:183], v[72:73], v[74:77]// 000000019DE4: D3F3004A 052A91B6
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[128:129], v[66:67], v[74:77]// 000000019DEC: D3F3004A 052A8580
	v_mfma_f32_16x16x32_fp8_fp8 v[216:219], v[130:131], v[68:69], v[74:77]// 000000019DF4: D3F300D8 052A8982
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[176:177], v[70:71], 0// 000000019DFC: D3F3004A 02028DB0
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[178:179], v[72:73], v[74:77]// 000000019E04: D3F3004A 052A91B2
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[132:133], v[66:67], v[74:77]// 000000019E0C: D3F3004A 052A8584
	v_mul_f32_e64 v234, v140, v142                             // 000000019E14: D10500EA 00031D8C
	v_mul_f32_e64 v235, v141, v143                             // 000000019E1C: D10500EB 00031F8D
	v_mfma_f32_16x16x32_fp8_fp8 v[208:211], v[134:135], v[68:69], v[74:77]// 000000019E24: D3F300D0 052A8986
	v_mul_f32_e32 v144, v141, v142                             // 000000019E2C: 0B211D8D
	v_mul_f32_e32 v231, v140, v143                             // 000000019E30: 0BCF1F8C
	v_pk_mul_f32 v[232:233], v[138:139], v[142:143]            // 000000019E34: D3B140E8 18031D8A
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[120:121], v[70:71], 0// 000000019E3C: D3F3004A 02028D78
	v_mul_f32_e32 v229, v139, v142                             // 000000019E44: 0BCB1D8B
	v_mul_f32_e32 v225, v138, v143                             // 000000019E48: 0BC31F8A
	v_add_u32_e32 v80, v166, v168                              // 000000019E4C: 68A151A6
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[122:123], v[72:73], v[74:77]// 000000019E50: D3F30046 052A917A
	buffer_load_dword v150, v80, s[28:31], 0 offen             // 000000019E58: E0501000 80079650
	buffer_load_dword v230, v80, s[28:31], 0 offen offset:64   // 000000019E60: E0501040 8007E650
	buffer_load_dword v228, v80, s[28:31], 0 offen offset:128  // 000000019E68: E0501080 8007E450
	buffer_load_dword v224, v80, s[28:31], 0 offen offset:192  // 000000019E70: E05010C0 8007E050
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[110:111], v[66:67], v[70:73]// 000000019E78: D3F30046 051A856E
	s_add_i32 s10, s36, s34                                    // 000000019E80: 810A2224
	v_mov_b32_e32 v175, s10                                    // 000000019E84: 7F5E020A
	s_add_i32 s10, s11, s34                                    // 000000019E88: 810A220B
	v_mfma_f32_16x16x32_fp8_fp8 v[204:207], v[112:113], v[68:69], v[70:73]// 000000019E8C: D3F300CC 051A8970
	v_mov_b32_e32 v151, s10                                    // 000000019E94: 7F2E020A
	buffer_load_dword v227, v175, s[16:19], 0 offen offset:8   // 000000019E98: E0501008 8004E3AF
	buffer_load_dword v226, v151, s[16:19], 0 offen offset:8   // 000000019EA0: E0501008 8004E297
	s_waitcnt lgkmcnt(5)                                       // 000000019EA8: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[188:189], v[212:213], 0// 000000019EAC: D3F30042 0203A9BC
	v_add_u32_e32 v87, 0x1000, v87                             // 000000019EB4: 68AEAEFF 00001000
	v_add_u32_e32 v70, 0x1000, v79                             // 000000019EBC: 688C9EFF 00001000
	v_add_u32_e32 v71, 0x1000, v78                             // 000000019EC4: 688E9CFF 00001000
	v_mfma_f32_16x16x32_fp8_fp8 v[78:81], v[190:191], v[214:215], v[66:69]// 000000019ECC: D3F3004E 050BADBE
	buffer_load_dwordx4 v[74:77], v71, s[20:23], 0 offen       // 000000019ED4: E05C1000 80054A47
	s_nop 1                                                    // 000000019EDC: BF800001
	buffer_load_dwordx4 v[66:69], v71, s[20:23], 0 offen offset:1024// 000000019EE0: E05C1400 80054247
	buffer_load_dwordx4 v[82:85], v70, s[20:23], 0 offen       // 000000019EE8: E05C1000 80055246
	s_nop 0                                                    // 000000019EF0: BF800000
	buffer_load_dwordx4 v[70:73], v70, s[20:23], 0 offen offset:1024// 000000019EF4: E05C1400 80054646
	s_waitcnt lgkmcnt(4)                                       // 000000019EFC: BF8CC47F
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[184:185], v[196:197], v[78:81]// 000000019F00: D3F30062 053B89B8
	buffer_load_dwordx4 v[90:93], v87, s[20:23], 0 offen       // 000000019F08: E05C1000 80055A57
	s_nop 1                                                    // 000000019F10: BF800001
	buffer_load_dwordx4 v[78:81], v87, s[20:23], 0 offen offset:1024// 000000019F14: E05C1400 80054E57
	buffer_load_dwordx4 v[94:97], v86, s[20:23], 0 offen       // 000000019F1C: E05C1000 80055E56
	s_nop 0                                                    // 000000019F24: BF800000
	buffer_load_dwordx4 v[86:89], v86, s[20:23], 0 offen offset:1024// 000000019F28: E05C1400 80055656
	v_mfma_f32_16x16x32_fp8_fp8 v[140:143], v[186:187], v[198:199], v[98:101]// 000000019F30: D3F3008C 058B8DBA
	s_waitcnt lgkmcnt(0)                                       // 000000019F38: BF8CC07F
	s_barrier                                                  // 000000019F3C: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[180:181], v[212:213], 0// 000000019F40: D3F30062 0203A9B4
	s_waitcnt vmcnt(15)                                        // 000000019F48: BF8C0F7F
	ds_write_b128 v114, v[220:223]                             // 000000019F4C: D9BE0000 0000DC72
	v_sub_u32_e32 v115, v115, v158                             // 000000019F54: 6AE73D73
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[182:183], v[214:215], v[98:101]// 000000019F58: D3F30062 058BADB6
	v_lshlrev_b32_e32 v173, 4, v115                            // 000000019F60: 255AE684
	v_add3_u32 v174, v173, s1, v114                            // 000000019F64: D1FF00AE 05C803AD
	s_waitcnt vmcnt(14)                                        // 000000019F6C: BF8C0F7E
	ds_write_b128 v174, v[102:105]                             // 000000019F70: D9BE0000 000066AE
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[128:129], v[196:197], v[98:101]// 000000019F78: D3F30072 058B8980
	v_add_u32_e32 v171, v174, v172                             // 000000019F80: 695759AE
	buffer_load_dwordx4 v[102:105], v236, s[24:27], 0 offen offset:384// 000000019F84: E05C1180 800666EC
	s_nop 0                                                    // 000000019F8C: BF800000
	buffer_load_dwordx4 v[98:101], v118, s[24:27], 0 offen offset:384// 000000019F90: E05C1180 80066276
	v_mfma_f32_16x16x32_fp8_fp8 v[116:119], v[130:131], v[198:199], v[114:117]// 000000019F98: D3F30074 05CB8D82
	v_fmac_f32_e32 v62, v200, v235                             // 000000019FA0: 767DD7C8
	v_fmac_f32_e32 v63, v201, v235                             // 000000019FA4: 767FD7C9
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[176:177], v[212:213], 0// 000000019FA8: D3F30088 0203A9B0
	v_fmac_f32_e32 v64, v202, v235                             // 000000019FB0: 7681D7CA
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[178:179], v[214:215], v[136:139]// 000000019FB4: D3F30088 0623ADB2
	v_fmac_f32_e32 v65, v203, v235                             // 000000019FBC: 7683D7CB
	v_fmac_f32_e32 v54, v216, v235                             // 000000019FC0: 766DD7D8
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[132:133], v[196:197], v[136:139]// 000000019FC4: D3F30088 06238984
	v_fmac_f32_e32 v55, v217, v235                             // 000000019FCC: 766FD7D9
	v_mfma_f32_16x16x32_fp8_fp8 v[200:203], v[134:135], v[198:199], v[136:139]// 000000019FD0: D3F300C8 06238D86
	v_fmac_f32_e32 v56, v218, v235                             // 000000019FD8: 7671D7DA
	v_fmac_f32_e32 v57, v219, v235                             // 000000019FDC: 7673D7DB
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[120:121], v[212:213], 0// 000000019FE0: D3F30088 0203A978
	v_fmac_f32_e32 v46, v208, v144                             // 000000019FE8: 765D21D0
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[122:123], v[214:215], v[136:139]// 000000019FEC: D3F30088 0623AD7A
	v_fmac_f32_e32 v47, v209, v144                             // 000000019FF4: 765F21D1
	v_fmac_f32_e32 v48, v210, v144                             // 000000019FF8: 766121D2
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[110:111], v[196:197], v[136:139]// 000000019FFC: D3F30088 0623896E
	v_fmac_f32_e32 v49, v211, v144                             // 00000001A004: 766321D3
	v_mfma_f32_16x16x32_fp8_fp8 v[196:199], v[112:113], v[198:199], v[136:139]// 00000001A008: D3F300C4 06238D70
	v_fmac_f32_e32 v38, v204, v144                             // 00000001A010: 764D21CC
	v_fmac_f32_e32 v39, v205, v144                             // 00000001A014: 764F21CD
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[188:189], v[192:193], 0// 00000001A018: D3F30088 020381BC
	v_fmac_f32_e32 v40, v206, v144                             // 00000001A020: 765121CE
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[190:191], v[194:195], v[136:139]// 00000001A024: D3F30088 062385BE
	v_fmac_f32_e32 v41, v207, v144                             // 00000001A02C: 765321CF
	v_fmac_f32_e32 v58, v140, v231                             // 00000001A030: 7675CF8C
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[184:185], v[146:147], v[136:139]// 00000001A034: D3F30088 062325B8
	v_fmac_f32_e32 v59, v141, v231                             // 00000001A03C: 7677CF8D
	v_mfma_f32_16x16x32_fp8_fp8 v[138:141], v[186:187], v[148:149], v[136:139]// 00000001A040: D3F3008A 062329BA
	v_fmac_f32_e32 v60, v142, v231                             // 00000001A048: 7679CF8E
	v_fmac_f32_e32 v61, v143, v231                             // 00000001A04C: 767BCF8F
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[180:181], v[192:193], 0// 00000001A050: D3F3008E 020381B4
	v_fmac_f32_e32 v50, v116, v231                             // 00000001A058: 7665CF74
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[182:183], v[194:195], v[142:145]// 00000001A05C: D3F3008E 063B85B6
	v_fmac_f32_e32 v51, v117, v231                             // 00000001A064: 7667CF75
	v_fmac_f32_e32 v52, v118, v231                             // 00000001A068: 7669CF76
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[128:129], v[146:147], v[142:145]// 00000001A06C: D3F30072 063B2580
	v_fmac_f32_e32 v53, v119, v231                             // 00000001A074: 766BCF77
	v_mfma_f32_16x16x32_fp8_fp8 v[116:119], v[130:131], v[148:149], v[114:117]// 00000001A078: D3F30074 05CB2982
	v_fmac_f32_e32 v42, v200, v234                             // 00000001A080: 7655D5C8
	v_fmac_f32_e32 v43, v201, v234                             // 00000001A084: 7657D5C9
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[176:177], v[192:193], 0// 00000001A088: D3F3008E 020381B0
	v_fmac_f32_e32 v44, v202, v234                             // 00000001A090: 7659D5CA
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[178:179], v[194:195], v[142:145]// 00000001A094: D3F3008E 063B85B2
	v_fmac_f32_e32 v45, v203, v234                             // 00000001A09C: 765BD5CB
	v_fmac_f32_e32 v34, v196, v234                             // 00000001A0A0: 7645D5C4
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[132:133], v[146:147], v[142:145]// 00000001A0A4: D3F3008E 063B2584
	v_fmac_f32_e32 v35, v197, v234                             // 00000001A0AC: 7647D5C5
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[134:135], v[148:149], v[142:145]// 00000001A0B0: D3F3008E 063B2986
	v_fmac_f32_e32 v36, v198, v234                             // 00000001A0B8: 7649D5C6
	v_fmac_f32_e32 v37, v199, v234                             // 00000001A0BC: 764BD5C7
	v_mfma_f32_16x16x32_fp8_fp8 v[196:199], v[120:121], v[192:193], 0// 00000001A0C0: D3F300C4 02038178
	v_fmac_f32_e32 v6, v138, v233                              // 00000001A0C8: 760DD38A
	v_mfma_f32_16x16x32_fp8_fp8 v[192:195], v[122:123], v[194:195], v[196:199]// 00000001A0CC: D3F300C0 0713857A
	v_fmac_f32_e32 v7, v139, v233                              // 00000001A0D4: 760FD38B
	v_fmac_f32_e32 v8, v140, v233                              // 00000001A0D8: 7611D38C
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[110:111], v[146:147], v[192:195]// 00000001A0DC: D3F30088 0703256E
	v_fmac_f32_e32 v9, v141, v233                              // 00000001A0E4: 7613D38D
	v_mfma_f32_16x16x32_fp8_fp8 v[138:141], v[112:113], v[148:149], v[136:139]// 00000001A0E8: D3F3008A 06232970
	v_fmac_f32_e32 v14, v116, v233                             // 00000001A0F0: 761DD374
	v_fmac_f32_e32 v15, v117, v233                             // 00000001A0F4: 761FD375
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[188:189], v[124:125], 0// 00000001A0F8: D3F30072 0202F9BC
	v_fmac_f32_e32 v16, v118, v233                             // 00000001A100: 7621D376
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[190:191], v[126:127], v[114:117]// 00000001A104: D3F30072 05CAFDBE
	v_fmac_f32_e32 v17, v119, v233                             // 00000001A10C: 7623D377
	v_fmac_f32_e32 v22, v142, v229                             // 00000001A110: 762DCB8E
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[184:185], v[106:107], v[114:117]// 00000001A114: D3F30072 05CAD5B8
	v_fmac_f32_e32 v23, v143, v229                             // 00000001A11C: 762FCB8F
	v_mfma_f32_16x16x32_fp8_fp8 v[116:119], v[186:187], v[108:109], v[114:117]// 00000001A120: D3F30074 05CAD9BA
	v_fmac_f32_e32 v24, v144, v229                             // 00000001A128: 7631CB90
	v_fmac_f32_e32 v25, v145, v229                             // 00000001A12C: 7633CB91
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[180:181], v[124:125], 0// 00000001A130: D3F3008E 0202F9B4
	v_fmac_f32_e32 v30, v138, v229                             // 00000001A138: 763DCB8A
	v_mfma_f32_16x16x32_fp8_fp8 v[142:145], v[182:183], v[126:127], v[142:145]// 00000001A13C: D3F3008E 063AFDB6
	v_fmac_f32_e32 v31, v139, v229                             // 00000001A144: 763FCB8B
	v_fmac_f32_e32 v32, v140, v229                             // 00000001A148: 7641CB8C
	v_mfma_f32_16x16x32_fp8_fp8 v[136:139], v[128:129], v[106:107], v[142:145]// 00000001A14C: D3F30088 063AD580
	v_fmac_f32_e32 v33, v141, v229                             // 00000001A154: 7643CB8D
	v_mfma_f32_16x16x32_fp8_fp8 v[128:131], v[130:131], v[108:109], v[136:139]// 00000001A158: D3F30080 0622D982
	v_fmac_f32_e32 v2, v116, v225                              // 00000001A160: 7605C374
	v_fmac_f32_e32 v3, v117, v225                              // 00000001A164: 7607C375
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[176:177], v[124:125], 0// 00000001A168: D3F30072 0202F9B0
	v_fmac_f32_e32 v4, v118, v225                              // 00000001A170: 7609C376
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[178:179], v[126:127], v[114:117]// 00000001A174: D3F30072 05CAFDB2
	v_fmac_f32_e32 v5, v119, v225                              // 00000001A17C: 760BC377
	s_nop 0                                                    // 00000001A180: BF800000
	v_fmac_f32_e32 v10, v128, v225                             // 00000001A184: 7615C380
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[132:133], v[106:107], v[114:117]// 00000001A188: D3F30072 05CAD584
	v_fmac_f32_e32 v11, v129, v225                             // 00000001A190: 7617C381
	v_mfma_f32_16x16x32_fp8_fp8 v[116:119], v[134:135], v[108:109], v[114:117]// 00000001A194: D3F30074 05CAD986
	v_fmac_f32_e32 v12, v130, v225                             // 00000001A19C: 7619C382
	v_fmac_f32_e32 v13, v131, v225                             // 00000001A1A0: 761BC383
	v_mfma_f32_16x16x32_fp8_fp8 v[128:131], v[120:121], v[124:125], 0// 00000001A1A4: D3F30080 0202F978
	s_nop 3                                                    // 00000001A1AC: BF800003
	v_fmac_f32_e32 v18, v116, v232                             // 00000001A1B0: 7625D174
	v_mfma_f32_16x16x32_fp8_fp8 v[120:123], v[122:123], v[126:127], v[128:131]// 00000001A1B4: D3F30078 0602FD7A
	v_fmac_f32_e32 v19, v117, v232                             // 00000001A1BC: 7627D175
	v_fmac_f32_e32 v20, v118, v232                             // 00000001A1C0: 7629D176
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[110:111], v[106:107], v[120:123]// 00000001A1C4: D3F30072 05E2D56E
	v_fmac_f32_e32 v21, v119, v232                             // 00000001A1CC: 762BD177
	v_mfma_f32_16x16x32_fp8_fp8 v[106:109], v[112:113], v[108:109], v[114:117]// 00000001A1D0: D3F3006A 05CAD970
	s_nop 6                                                    // 00000001A1D8: BF800006
	v_fmac_f32_e32 v26, v106, v232                             // 00000001A1DC: 7635D16A
	v_fmac_f32_e32 v27, v107, v232                             // 00000001A1E0: 7637D16B
	v_fmac_f32_e32 v28, v108, v232                             // 00000001A1E4: 7639D16C
	v_fmac_f32_e32 v29, v109, v232                             // 00000001A1E8: 763BD16D
	s_waitcnt lgkmcnt(0)                                       // 00000001A1EC: BF8CC07F
	s_barrier                                                  // 00000001A1F0: BF8A0000
	ds_read_b128 v[134:137], v152                              // 00000001A1F4: D9FE0000 86000098
	ds_read_b128 v[130:133], v153                              // 00000001A1FC: D9FE0000 82000099
	ds_read_b128 v[126:129], v152 offset:2048                  // 00000001A204: D9FE0800 7E000098
	ds_read_b128 v[122:125], v153 offset:2048                  // 00000001A20C: D9FE0800 7A000099
	ds_read_b128 v[118:121], v152 offset:4096                  // 00000001A214: D9FE1000 76000098
	ds_read_b128 v[114:117], v153 offset:4096                  // 00000001A21C: D9FE1000 72000099
	ds_read_b128 v[110:113], v152 offset:6144                  // 00000001A224: D9FE1800 6E000098
	ds_read_b128 v[106:109], v153 offset:6144                  // 00000001A22C: D9FE1800 6A000099
	v_add_u32_e32 v138, v166, v167                             // 00000001A234: 69154FA6
	buffer_load_dword v143, v175, s[16:19], 0 offen offset:12  // 00000001A238: E050100C 80048FAF
	buffer_load_dword v142, v151, s[16:19], 0 offen offset:12  // 00000001A240: E050100C 80048E97
	buffer_load_dword v141, v138, s[28:31], 0 offen            // 00000001A248: E0501000 80078D8A
	buffer_load_dword v140, v138, s[28:31], 0 offen offset:64  // 00000001A250: E0501040 80078C8A
	buffer_load_dword v139, v138, s[28:31], 0 offen offset:128 // 00000001A258: E0501080 80078B8A
	s_nop 0                                                    // 00000001A260: BF800000
	buffer_load_dword v138, v138, s[28:31], 0 offen offset:192 // 00000001A264: E05010C0 80078A8A
	s_waitcnt vmcnt(16)                                        // 00000001A26C: BF8C4F70
	v_pk_mul_f32 v[150:151], v[150:151], v[226:227] op_sel_hi:[0,1]// 00000001A270: D3B14096 1003C596
	v_pk_mul_f32 v[148:149], v[230:231], v[226:227] op_sel_hi:[0,1]// 00000001A278: D3B14094 1003C5E6
	v_pk_mul_f32 v[146:147], v[228:229], v[226:227] op_sel_hi:[0,1]// 00000001A280: D3B14092 1003C5E4
	v_pk_mul_f32 v[144:145], v[224:225], v[226:227] op_sel_hi:[0,1]// 00000001A288: D3B14090 1003C5E0
	s_add_i32 s4, s4, 2                                        // 00000001A290: 81048204
	v_add_u32_e32 v159, 0x1000, v159                           // 00000001A294: 693F3EFF 00001000
	v_add_u32_e32 v160, 0x1000, v160                           // 00000001A29C: 694140FF 00001000
	v_add_u32_e32 v161, 0x1000, v161                           // 00000001A2A4: 694342FF 00001000
	v_add_u32_e32 v162, 0x1000, v162                           // 00000001A2AC: 694544FF 00001000
	v_add_u32_e32 v163, v163, v165                             // 00000001A2B4: 69474BA3
	v_add_u32_e32 v167, s7, v167                               // 00000001A2B8: 694F4E07
	v_add_u32_e32 v168, s7, v168                               // 00000001A2BC: 69515007
	s_add_i32 s34, s34, 8                                      // 00000001A2C0: 81228822
	v_add_u32_e32 v169, 0x100, v169                            // 00000001A2C4: 695352FF 00000100
	s_cmp_lt_i32 s4, s5                                        // 00000001A2CC: BF040504
	v_add_u32_e32 v157, 0x100, v157                            // 00000001A2D0: 693B3AFF 00000100
	s_cbranch_scc1 64926                                       // 00000001A2D8: BF85FD9E <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi256ELi128ELi16ELi16ELi16ELi16ELi4ELi4ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x754>
	s_waitcnt vmcnt(9) lgkmcnt(7)                              // 00000001A2DC: BF8C0779
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[94:95], v[134:135], 0// 00000001A2E0: D3F300A4 02030D5E
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[96:97], v[136:137], v[164:167]// 00000001A2E8: D3F300A4 06931160
	s_waitcnt vmcnt(8) lgkmcnt(6)                              // 00000001A2F0: BF8C0678
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[86:87], v[130:131], v[164:167]// 00000001A2F4: D3F300A4 06930556
	v_mfma_f32_16x16x32_fp8_fp8 v[204:207], v[88:89], v[132:133], v[164:167]// 00000001A2FC: D3F300CC 06930958
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[90:91], v[134:135], 0// 00000001A304: D3F300A4 02030D5A
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[92:93], v[136:137], v[164:167]// 00000001A30C: D3F300A4 0693115C
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[78:79], v[130:131], v[164:167]// 00000001A314: D3F300A4 0693054E
	v_mfma_f32_16x16x32_fp8_fp8 v[200:203], v[80:81], v[132:133], v[164:167]// 00000001A31C: D3F300C8 06930950
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[82:83], v[134:135], 0// 00000001A324: D3F300A4 02030D52
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[84:85], v[136:137], v[164:167]// 00000001A32C: D3F300A4 06931154
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[70:71], v[130:131], v[164:167]// 00000001A334: D3F300A4 06930546
	v_mfma_f32_16x16x32_fp8_fp8 v[196:199], v[72:73], v[132:133], v[164:167]// 00000001A33C: D3F300C4 06930948
	v_mfma_f32_16x16x32_fp8_fp8 v[164:167], v[74:75], v[134:135], 0// 00000001A344: D3F300A4 02030D4A
	v_mfma_f32_16x16x32_fp8_fp8 v[134:137], v[76:77], v[136:137], v[164:167]// 00000001A34C: D3F30086 0693114C
	v_mfma_f32_16x16x32_fp8_fp8 v[134:137], v[66:67], v[130:131], v[134:137]// 00000001A354: D3F30086 061B0542
	v_mfma_f32_16x16x32_fp8_fp8 v[192:195], v[68:69], v[132:133], v[134:137]// 00000001A35C: D3F300C0 061B0944
	s_nop 5                                                    // 00000001A364: BF800005
	v_add_u32_e32 v136, v154, v162                             // 00000001A368: 6911459A
	v_add_u32_e32 v135, v154, v161                             // 00000001A36C: 690F439A
	s_waitcnt lgkmcnt(5)                                       // 00000001A370: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[130:133], v[94:95], v[126:127], 0// 00000001A374: D3F30082 0202FD5E
	v_add_u32_e32 v134, v154, v160                             // 00000001A37C: 690D419A
	v_add_u32_e32 v154, v154, v159                             // 00000001A380: 69353F9A
	s_mov_b32 s20, s6                                          // 00000001A384: BE940006
	v_mfma_f32_16x16x32_fp8_fp8 v[130:133], v[96:97], v[128:129], v[130:133]// 00000001A388: D3F30082 060B0160
	s_mov_b32 s21, s0                                          // 00000001A390: BE950000
	buffer_load_dwordx4 v[180:183], v136, s[20:23], 0 offen offset:2048// 00000001A394: E05C1800 8005B488
	buffer_load_dwordx4 v[166:169], v135, s[20:23], 0 offen offset:2048// 00000001A39C: E05C1800 8005A687
	s_waitcnt lgkmcnt(4)                                       // 00000001A3A4: BF8CC47F
	v_mfma_f32_16x16x32_fp8_fp8 v[130:133], v[86:87], v[122:123], v[130:133]// 00000001A3A8: D3F30082 060AF556
	buffer_load_dwordx4 v[158:161], v134, s[20:23], 0 offen offset:2048// 00000001A3B0: E05C1800 80059E86
	s_nop 0                                                    // 00000001A3B8: BF800000
	buffer_load_dwordx4 v[134:137], v154, s[20:23], 0 offen offset:2048// 00000001A3BC: E05C1800 8005869A
	v_subrev_u32_e32 v155, s35, v154                           // 00000001A3C4: 6D373423
	v_add_u32_e32 v162, 0xc00, v155                            // 00000001A3C8: 694536FF 00000C00
	v_mfma_f32_16x16x32_fp8_fp8 v[188:191], v[88:89], v[124:125], v[130:133]// 00000001A3D0: D3F300BC 060AF958
	s_nop 2                                                    // 00000001A3D8: BF800002
	buffer_load_dwordx4 v[130:133], v154, s[20:23], 0 offen offset:3072// 00000001A3DC: E05C1C00 8005829A
	s_nop 0                                                    // 00000001A3E4: BF800000
	buffer_load_dwordx4 v[154:157], v162, s[20:23], 0 offen    // 00000001A3E8: E05C1000 80059AA2
	v_subrev_u32_e32 v162, s35, v162                           // 00000001A3F0: 6D454423
	v_subrev_u32_e32 v170, s35, v162                           // 00000001A3F4: 6D554423
	v_mfma_f32_16x16x32_fp8_fp8 v[184:187], v[90:91], v[126:127], 0// 00000001A3F8: D3F300B8 0202FD5A
	buffer_load_dwordx4 v[162:165], v162, s[20:23], 0 offen    // 00000001A400: E05C1000 8005A2A2
	s_nop 0                                                    // 00000001A408: BF800000
	buffer_load_dwordx4 v[176:179], v170, s[20:23], 0 offen    // 00000001A40C: E05C1000 8005B0AA
	s_waitcnt lgkmcnt(0)                                       // 00000001A414: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[184:187], v[92:93], v[128:129], v[184:187]// 00000001A418: D3F300B8 06E3015C
	s_barrier                                                  // 00000001A420: BF8A0000
	v_add_u32_e32 v170, v174, v172                             // 00000001A424: 695559AE
	v_mfma_f32_16x16x32_fp8_fp8 v[184:187], v[78:79], v[122:123], v[184:187]// 00000001A428: D3F300B8 06E2F54E
	s_waitcnt vmcnt(15)                                        // 00000001A430: BF8C0F7F
	ds_write_b128 v170, v[102:105]                             // 00000001A434: D9BE0000 000066AA
	v_add_u32_e32 v102, v170, v173                             // 00000001A43C: 68CD5BAA
	s_waitcnt vmcnt(14)                                        // 00000001A440: BF8C0F7E
	ds_write_b128 v102, v[98:101] offset:128                   // 00000001A444: D9BE0080 00006266
	v_mfma_f32_16x16x32_fp8_fp8 v[184:187], v[80:81], v[124:125], v[184:187]// 00000001A44C: D3F300B8 06E2F950
	v_fmac_f32_e32 v62, v204, v151                             // 00000001A454: 767D2FCC
	v_fmac_f32_e32 v63, v205, v151                             // 00000001A458: 767F2FCD
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[82:83], v[126:127], 0// 00000001A45C: D3F30062 0202FD52
	v_fmac_f32_e32 v64, v206, v151                             // 00000001A464: 76812FCE
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[84:85], v[128:129], v[98:101]// 00000001A468: D3F30062 058B0154
	v_fmac_f32_e32 v65, v207, v151                             // 00000001A470: 76832FCF
	v_fmac_f32_e32 v54, v200, v151                             // 00000001A474: 766D2FC8
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[70:71], v[122:123], v[98:101]// 00000001A478: D3F30062 058AF546
	v_fmac_f32_e32 v55, v201, v151                             // 00000001A480: 766F2FC9
	v_mfma_f32_16x16x32_fp8_fp8 v[170:173], v[72:73], v[124:125], v[98:101]// 00000001A484: D3F300AA 058AF948
	v_fmac_f32_e32 v56, v202, v151                             // 00000001A48C: 76712FCA
	v_fmac_f32_e32 v57, v203, v151                             // 00000001A490: 76732FCB
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[74:75], v[126:127], 0// 00000001A494: D3F30062 0202FD4A
	v_fmac_f32_e32 v46, v196, v150                             // 00000001A49C: 765D2DC4
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[76:77], v[128:129], v[98:101]// 00000001A4A0: D3F30062 058B014C
	v_fmac_f32_e32 v47, v197, v150                             // 00000001A4A8: 765F2DC5
	v_fmac_f32_e32 v48, v198, v150                             // 00000001A4AC: 76612DC6
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[66:67], v[122:123], v[98:101]// 00000001A4B0: D3F30062 058AF542
	v_fmac_f32_e32 v49, v199, v150                             // 00000001A4B8: 76632DC7
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[68:69], v[124:125], v[98:101]// 00000001A4BC: D3F30062 058AF944
	v_fmac_f32_e32 v38, v192, v150                             // 00000001A4C4: 764D2DC0
	v_fmac_f32_e32 v39, v193, v150                             // 00000001A4C8: 764F2DC1
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[94:95], v[118:119], 0// 00000001A4CC: D3F30066 0202ED5E
	v_fmac_f32_e32 v40, v194, v150                             // 00000001A4D4: 76512DC2
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[96:97], v[120:121], v[102:105]// 00000001A4D8: D3F30066 059AF160
	v_fmac_f32_e32 v41, v195, v150                             // 00000001A4E0: 76532DC3
	v_fmac_f32_e32 v58, v188, v149                             // 00000001A4E4: 76752BBC
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[86:87], v[114:115], v[102:105]// 00000001A4E8: D3F30066 059AE556
	v_fmac_f32_e32 v59, v189, v149                             // 00000001A4F0: 76772BBD
	v_mfma_f32_16x16x32_fp8_fp8 v[126:129], v[88:89], v[116:117], v[102:105]// 00000001A4F4: D3F3007E 059AE958
	v_fmac_f32_e32 v60, v190, v149                             // 00000001A4FC: 76792BBE
	v_fmac_f32_e32 v61, v191, v149                             // 00000001A500: 767B2BBF
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[90:91], v[118:119], 0// 00000001A504: D3F30066 0202ED5A
	v_fmac_f32_e32 v50, v184, v149                             // 00000001A50C: 76652BB8
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[92:93], v[120:121], v[102:105]// 00000001A510: D3F30066 059AF15C
	v_fmac_f32_e32 v51, v185, v149                             // 00000001A518: 76672BB9
	v_fmac_f32_e32 v52, v186, v149                             // 00000001A51C: 76692BBA
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[78:79], v[114:115], v[102:105]// 00000001A520: D3F30066 059AE54E
	v_fmac_f32_e32 v53, v187, v149                             // 00000001A528: 766B2BBB
	v_mfma_f32_16x16x32_fp8_fp8 v[122:125], v[80:81], v[116:117], v[102:105]// 00000001A52C: D3F3007A 059AE950
	v_fmac_f32_e32 v42, v170, v148                             // 00000001A534: 765529AA
	v_fmac_f32_e32 v43, v171, v148                             // 00000001A538: 765729AB
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[82:83], v[118:119], 0// 00000001A53C: D3F30066 0202ED52
	v_fmac_f32_e32 v44, v172, v148                             // 00000001A544: 765929AC
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[84:85], v[120:121], v[102:105]// 00000001A548: D3F30066 059AF154
	v_fmac_f32_e32 v45, v173, v148                             // 00000001A550: 765B29AD
	v_fmac_f32_e32 v34, v98, v148                              // 00000001A554: 76452962
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[70:71], v[114:115], v[102:105]// 00000001A558: D3F30066 059AE546
	v_fmac_f32_e32 v35, v99, v148                              // 00000001A560: 76472963
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[72:73], v[116:117], v[102:105]// 00000001A564: D3F30066 059AE948
	v_fmac_f32_e32 v36, v100, v148                             // 00000001A56C: 76492964
	v_fmac_f32_e32 v37, v101, v148                             // 00000001A570: 764B2965
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[74:75], v[118:119], 0// 00000001A574: D3F30062 0202ED4A
	v_fmac_f32_e32 v6, v126, v147                              // 00000001A57C: 760D277E
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[76:77], v[120:121], v[98:101]// 00000001A580: D3F30062 058AF14C
	v_fmac_f32_e32 v7, v127, v147                              // 00000001A588: 760F277F
	v_fmac_f32_e32 v8, v128, v147                              // 00000001A58C: 76112780
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[66:67], v[114:115], v[98:101]// 00000001A590: D3F30062 058AE542
	v_fmac_f32_e32 v9, v129, v147                              // 00000001A598: 76132781
	v_mfma_f32_16x16x32_fp8_fp8 v[98:101], v[68:69], v[116:117], v[98:101]// 00000001A59C: D3F30062 058AE944
	v_fmac_f32_e32 v14, v122, v147                             // 00000001A5A4: 761D277A
	v_fmac_f32_e32 v15, v123, v147                             // 00000001A5A8: 761F277B
	v_mfma_f32_16x16x32_fp8_fp8 v[114:117], v[94:95], v[110:111], 0// 00000001A5AC: D3F30072 0202DD5E
	v_fmac_f32_e32 v16, v124, v147                             // 00000001A5B4: 7621277C
	v_mfma_f32_16x16x32_fp8_fp8 v[94:97], v[96:97], v[112:113], v[114:117]// 00000001A5B8: D3F3005E 05CAE160
	v_fmac_f32_e32 v17, v125, v147                             // 00000001A5C0: 7623277D
	v_fmac_f32_e32 v22, v102, v146                             // 00000001A5C4: 762D2566
	v_mfma_f32_16x16x32_fp8_fp8 v[94:97], v[86:87], v[106:107], v[94:97]// 00000001A5C8: D3F3005E 057AD556
	v_fmac_f32_e32 v23, v103, v146                             // 00000001A5D0: 762F2567
	v_mfma_f32_16x16x32_fp8_fp8 v[94:97], v[88:89], v[108:109], v[94:97]// 00000001A5D4: D3F3005E 057AD958
	v_fmac_f32_e32 v24, v104, v146                             // 00000001A5DC: 76312568
	v_fmac_f32_e32 v25, v105, v146                             // 00000001A5E0: 76332569
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[90:91], v[110:111], 0// 00000001A5E4: D3F30056 0202DD5A
	v_fmac_f32_e32 v30, v98, v146                              // 00000001A5EC: 763D2562
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[92:93], v[112:113], v[86:89]// 00000001A5F0: D3F30056 055AE15C
	v_fmac_f32_e32 v31, v99, v146                              // 00000001A5F8: 763F2563
	v_fmac_f32_e32 v32, v100, v146                             // 00000001A5FC: 76412564
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[78:79], v[106:107], v[86:89]// 00000001A600: D3F30056 055AD54E
	v_fmac_f32_e32 v33, v101, v146                             // 00000001A608: 76432565
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[80:81], v[108:109], v[86:89]// 00000001A60C: D3F30056 055AD950
	v_fmac_f32_e32 v2, v94, v145                               // 00000001A614: 7605235E
	v_fmac_f32_e32 v3, v95, v145                               // 00000001A618: 7607235F
	v_mfma_f32_16x16x32_fp8_fp8 v[78:81], v[82:83], v[110:111], 0// 00000001A61C: D3F3004E 0202DD52
	v_fmac_f32_e32 v4, v96, v145                               // 00000001A624: 76092360
	v_mfma_f32_16x16x32_fp8_fp8 v[78:81], v[84:85], v[112:113], v[78:81]// 00000001A628: D3F3004E 053AE154
	v_fmac_f32_e32 v5, v97, v145                               // 00000001A630: 760B2361
	s_nop 0                                                    // 00000001A634: BF800000
	v_fmac_f32_e32 v10, v86, v145                              // 00000001A638: 76152356
	v_mfma_f32_16x16x32_fp8_fp8 v[78:81], v[70:71], v[106:107], v[78:81]// 00000001A63C: D3F3004E 053AD546
	v_fmac_f32_e32 v11, v87, v145                              // 00000001A644: 76172357
	v_mfma_f32_16x16x32_fp8_fp8 v[78:81], v[72:73], v[108:109], v[78:81]// 00000001A648: D3F3004E 053AD948
	v_fmac_f32_e32 v12, v88, v145                              // 00000001A650: 76192358
	v_fmac_f32_e32 v13, v89, v145                              // 00000001A654: 761B2359
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[74:75], v[110:111], 0// 00000001A658: D3F30046 0202DD4A
	s_nop 3                                                    // 00000001A660: BF800003
	v_fmac_f32_e32 v18, v78, v144                              // 00000001A664: 7625214E
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[76:77], v[112:113], v[70:73]// 00000001A668: D3F30046 051AE14C
	v_fmac_f32_e32 v19, v79, v144                              // 00000001A670: 7627214F
	v_fmac_f32_e32 v20, v80, v144                              // 00000001A674: 76292150
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[66:67], v[106:107], v[70:73]// 00000001A678: D3F30046 051AD542
	v_fmac_f32_e32 v21, v81, v144                              // 00000001A680: 762B2151
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[68:69], v[108:109], v[70:73]// 00000001A684: D3F30042 051AD944
	s_nop 6                                                    // 00000001A68C: BF800006
	v_fmac_f32_e32 v26, v66, v144                              // 00000001A690: 76352142
	v_fmac_f32_e32 v27, v67, v144                              // 00000001A694: 76372143
	v_fmac_f32_e32 v28, v68, v144                              // 00000001A698: 76392144
	v_fmac_f32_e32 v29, v69, v144                              // 00000001A69C: 763B2145
	s_waitcnt lgkmcnt(0)                                       // 00000001A6A0: BF8CC07F
	s_barrier                                                  // 00000001A6A4: BF8A0000
	ds_read_b128 v[70:73], v152                                // 00000001A6A8: D9FE0000 46000098
	ds_read_b128 v[92:95], v152 offset:2048                    // 00000001A6B0: D9FE0800 5C000098
	s_waitcnt vmcnt(7) lgkmcnt(1)                              // 00000001A6B8: BF8C0177
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[180:181], v[70:71], 0// 00000001A6BC: D3F30042 02028DB4
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[182:183], v[72:73], v[66:69]// 00000001A6C4: D3F3004A 050A91B6
	s_nop 5                                                    // 00000001A6CC: BF800005
	ds_read_b128 v[66:69], v153                                // 00000001A6D0: D9FE0000 42000099
	ds_read_b128 v[88:91], v153 offset:2048                    // 00000001A6D8: D9FE0800 58000099
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 00000001A6E0: BF8C0170
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[176:177], v[66:67], v[74:77]// 00000001A6E4: D3F3004A 052A85B0
	v_mfma_f32_16x16x32_fp8_fp8 v[116:119], v[178:179], v[68:69], v[74:77]// 00000001A6EC: D3F30074 052A89B2
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[166:167], v[70:71], 0// 00000001A6F4: D3F3004A 02028DA6
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[168:169], v[72:73], v[74:77]// 00000001A6FC: D3F3004A 052A91A8
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[162:163], v[66:67], v[74:77]// 00000001A704: D3F3004A 052A85A2
	v_mfma_f32_16x16x32_fp8_fp8 v[112:115], v[164:165], v[68:69], v[74:77]// 00000001A70C: D3F30070 052A89A4
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[158:159], v[70:71], 0// 00000001A714: D3F3004A 02028D9E
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[160:161], v[72:73], v[74:77]// 00000001A71C: D3F3004A 052A91A0
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[154:155], v[66:67], v[74:77]// 00000001A724: D3F3004A 052A859A
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[156:157], v[68:69], v[74:77]// 00000001A72C: D3F3006C 052A899C
	v_mfma_f32_16x16x32_fp8_fp8 v[74:77], v[134:135], v[70:71], 0// 00000001A734: D3F3004A 02028D86
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[136:137], v[72:73], v[74:77]// 00000001A73C: D3F30046 052A9188
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[130:131], v[66:67], v[70:73]// 00000001A744: D3F30046 051A8582
	v_mfma_f32_16x16x32_fp8_fp8 v[104:107], v[132:133], v[68:69], v[70:73]// 00000001A74C: D3F30068 051A8984
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[180:181], v[92:93], 0// 00000001A754: D3F30042 0202B9B4
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[182:183], v[94:95], v[66:69]// 00000001A75C: D3F30042 050ABDB6
	s_waitcnt lgkmcnt(0)                                       // 00000001A764: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[176:177], v[88:89], v[66:69]// 00000001A768: D3F30042 050AB1B0
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[178:179], v[90:91], v[66:69]// 00000001A770: D3F30054 050AB5B2
	s_mul_i32 s4, s33, s14                                     // 00000001A778: 92040E21
	s_add_i32 s4, s4, s13                                      // 00000001A77C: 81040D04
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[166:167], v[92:93], 0// 00000001A780: D3F30042 0202B9A6
	v_mul_f32_e64 v122, v140, v142                             // 00000001A788: D105007A 00031D8C
	v_mul_f32_e64 v123, v141, v143                             // 00000001A790: D105007B 00031F8D
	v_mul_f32_e32 v70, v141, v142                              // 00000001A798: 0A8D1D8D
	v_mul_f32_e32 v126, v143, v140                             // 00000001A79C: 0AFD198F
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[168:169], v[94:95], v[66:69]// 00000001A7A0: D3F30042 050ABDA8
	v_mul_f32_e64 v120, v138, v142                             // 00000001A7A8: D1050078 00031D8A
	v_mul_f32_e64 v121, v139, v143                             // 00000001A7B0: D1050079 00031F8B
	v_mul_f32_e32 v125, v139, v142                             // 00000001A7B8: 0AFB1D8B
	v_mul_f32_e32 v124, v143, v138                             // 00000001A7BC: 0AF9158F
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[162:163], v[88:89], v[66:69]// 00000001A7C0: D3F30042 050AB1A2
	v_fmac_f32_e32 v62, v116, v123                             // 00000001A7C8: 767CF774
	ds_read_b128 v[96:99], v152 offset:4096                    // 00000001A7CC: D9FE1000 60000098
	ds_read_b128 v[76:79], v152 offset:6144                    // 00000001A7D4: D9FE1800 4C000098
	v_mfma_f32_16x16x32_fp8_fp8 v[72:75], v[164:165], v[90:91], v[66:69]// 00000001A7DC: D3F30048 050AB5A4
	ds_read_b128 v[80:83], v153 offset:4096                    // 00000001A7E4: D9FE1000 50000099
	s_nop 1                                                    // 00000001A7EC: BF800001
	ds_read_b128 v[66:69], v153 offset:6144                    // 00000001A7F0: D9FE1800 42000099
	v_fmac_f32_e32 v63, v117, v123                             // 00000001A7F8: 767EF775
	v_mfma_f32_16x16x32_fp8_fp8 v[100:103], v[158:159], v[92:93], 0// 00000001A7FC: D3F30064 0202B99E
	v_fmac_f32_e32 v64, v118, v123                             // 00000001A804: 7680F776
	v_mfma_f32_16x16x32_fp8_fp8 v[100:103], v[160:161], v[94:95], v[100:103]// 00000001A808: D3F30064 0592BDA0
	v_fmac_f32_e32 v65, v119, v123                             // 00000001A810: 7682F777
	v_fmac_f32_e32 v54, v112, v123                             // 00000001A814: 766CF770
	v_mfma_f32_16x16x32_fp8_fp8 v[100:103], v[154:155], v[88:89], v[100:103]// 00000001A818: D3F30064 0592B19A
	v_fmac_f32_e32 v55, v113, v123                             // 00000001A820: 766EF771
	v_mfma_f32_16x16x32_fp8_fp8 v[100:103], v[156:157], v[90:91], v[100:103]// 00000001A824: D3F30064 0592B59C
	v_fmac_f32_e32 v56, v114, v123                             // 00000001A82C: 7670F772
	v_fmac_f32_e32 v57, v115, v123                             // 00000001A830: 7672F773
	v_mfma_f32_16x16x32_fp8_fp8 v[112:115], v[134:135], v[92:93], 0// 00000001A834: D3F30070 0202B986
	v_fmac_f32_e32 v46, v108, v70                              // 00000001A83C: 765C8D6C
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[136:137], v[94:95], v[112:115]// 00000001A840: D3F3005C 05C2BD88
	v_fmac_f32_e32 v47, v109, v70                              // 00000001A848: 765E8D6D
	v_fmac_f32_e32 v48, v110, v70                              // 00000001A84C: 76608D6E
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[130:131], v[88:89], v[92:95]// 00000001A850: D3F3005C 0572B182
	v_fmac_f32_e32 v49, v111, v70                              // 00000001A858: 76628D6F
	v_mfma_f32_16x16x32_fp8_fp8 v[88:91], v[132:133], v[90:91], v[92:95]// 00000001A85C: D3F30058 0572B584
	v_fmac_f32_e32 v38, v104, v70                              // 00000001A864: 764C8D68
	v_fmac_f32_e32 v39, v105, v70                              // 00000001A868: 764E8D69
	s_waitcnt lgkmcnt(3)                                       // 00000001A86C: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[180:181], v[96:97], 0// 00000001A870: D3F3005C 0202C1B4
	v_fmac_f32_e32 v40, v106, v70                              // 00000001A878: 76508D6A
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[182:183], v[98:99], v[92:95]// 00000001A87C: D3F3005C 0572C5B6
	v_fmac_f32_e32 v41, v107, v70                              // 00000001A884: 76528D6B
	v_fmac_f32_e32 v58, v84, v126                              // 00000001A888: 7674FD54
	s_waitcnt lgkmcnt(1)                                       // 00000001A88C: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[176:177], v[80:81], v[92:95]// 00000001A890: D3F3005C 0572A1B0
	v_fmac_f32_e32 v59, v85, v126                              // 00000001A898: 7676FD55
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[178:179], v[82:83], v[92:95]// 00000001A89C: D3F3005C 0572A5B2
	v_fmac_f32_e32 v60, v86, v126                              // 00000001A8A4: 7678FD56
	v_fmac_f32_e32 v61, v87, v126                              // 00000001A8A8: 767AFD57
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[166:167], v[96:97], 0// 00000001A8AC: D3F30054 0202C1A6
	v_fmac_f32_e32 v50, v72, v126                              // 00000001A8B4: 7664FD48
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[168:169], v[98:99], v[84:87]// 00000001A8B8: D3F30054 0552C5A8
	v_fmac_f32_e32 v51, v73, v126                              // 00000001A8C0: 7666FD49
	v_fmac_f32_e32 v52, v74, v126                              // 00000001A8C4: 7668FD4A
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[162:163], v[80:81], v[84:87]// 00000001A8C8: D3F30046 0552A1A2
	v_fmac_f32_e32 v53, v75, v126                              // 00000001A8D0: 766AFD4B
	v_mfma_f32_16x16x32_fp8_fp8 v[72:75], v[164:165], v[82:83], v[70:73]// 00000001A8D4: D3F30048 051AA5A4
	v_fmac_f32_e32 v42, v100, v122                             // 00000001A8DC: 7654F564
	v_fmac_f32_e32 v43, v101, v122                             // 00000001A8E0: 7656F565
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[158:159], v[96:97], 0// 00000001A8E4: D3F30054 0202C19E
	v_fmac_f32_e32 v44, v102, v122                             // 00000001A8EC: 7658F566
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[160:161], v[98:99], v[84:87]// 00000001A8F0: D3F30054 0552C5A0
	v_fmac_f32_e32 v45, v103, v122                             // 00000001A8F8: 765AF567
	v_fmac_f32_e32 v34, v88, v122                              // 00000001A8FC: 7644F558
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[154:155], v[80:81], v[84:87]// 00000001A900: D3F30054 0552A19A
	v_fmac_f32_e32 v35, v89, v122                              // 00000001A908: 7646F559
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[156:157], v[82:83], v[84:87]// 00000001A90C: D3F30056 0552A59C
	v_fmac_f32_e32 v36, v90, v122                              // 00000001A914: 7648F55A
	v_fmac_f32_e32 v37, v91, v122                              // 00000001A918: 764AF55B
	v_mfma_f32_16x16x32_fp8_fp8 v[100:103], v[134:135], v[96:97], 0// 00000001A91C: D3F30064 0202C186
	v_fmac_f32_e32 v6, v92, v121                               // 00000001A924: 760CF35C
	v_mfma_f32_16x16x32_fp8_fp8 v[96:99], v[136:137], v[98:99], v[100:103]// 00000001A928: D3F30060 0592C588
	v_fmac_f32_e32 v7, v93, v121                               // 00000001A930: 760EF35D
	v_fmac_f32_e32 v8, v94, v121                               // 00000001A934: 7610F35E
	v_mfma_f32_16x16x32_fp8_fp8 v[90:93], v[130:131], v[80:81], v[96:99]// 00000001A938: D3F3005A 0582A182
	v_fmac_f32_e32 v9, v95, v121                               // 00000001A940: 7612F35F
	v_mfma_f32_16x16x32_fp8_fp8 v[82:85], v[132:133], v[82:83], v[90:93]// 00000001A944: D3F30052 056AA584
	v_fmac_f32_e32 v14, v72, v121                              // 00000001A94C: 761CF348
	v_fmac_f32_e32 v15, v73, v121                              // 00000001A950: 761EF349
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[180:181], v[76:77], 0// 00000001A954: D3F30046 020299B4
	v_fmac_f32_e32 v16, v74, v121                              // 00000001A95C: 7620F34A
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[182:183], v[78:79], v[70:73]// 00000001A960: D3F30046 051A9DB6
	v_fmac_f32_e32 v17, v75, v121                              // 00000001A968: 7622F34B
	v_fmac_f32_e32 v22, v86, v125                              // 00000001A96C: 762CFB56
	s_waitcnt lgkmcnt(0)                                       // 00000001A970: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[176:177], v[66:67], v[70:73]// 00000001A974: D3F30046 051A85B0
	v_fmac_f32_e32 v23, v87, v125                              // 00000001A97C: 762EFB57
	v_mfma_f32_16x16x32_fp8_fp8 v[72:75], v[178:179], v[68:69], v[70:73]// 00000001A980: D3F30048 051A89B2
	v_fmac_f32_e32 v24, v88, v125                              // 00000001A988: 7630FB58
	v_fmac_f32_e32 v25, v89, v125                              // 00000001A98C: 7632FB59
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[166:167], v[76:77], 0// 00000001A990: D3F30056 020299A6
	v_fmac_f32_e32 v30, v82, v125                              // 00000001A998: 763CFB52
	v_mfma_f32_16x16x32_fp8_fp8 v[86:89], v[168:169], v[78:79], v[86:89]// 00000001A99C: D3F30056 055A9DA8
	v_fmac_f32_e32 v31, v83, v125                              // 00000001A9A4: 763EFB53
	v_fmac_f32_e32 v32, v84, v125                              // 00000001A9A8: 7640FB54
	v_mfma_f32_16x16x32_fp8_fp8 v[80:83], v[162:163], v[66:67], v[86:89]// 00000001A9AC: D3F30050 055A85A2
	v_fmac_f32_e32 v33, v85, v125                              // 00000001A9B4: 7642FB55
	v_mfma_f32_16x16x32_fp8_fp8 v[80:83], v[164:165], v[68:69], v[80:83]// 00000001A9B8: D3F30050 054289A4
	v_fmac_f32_e32 v2, v72, v124                               // 00000001A9C0: 7604F948
	v_fmac_f32_e32 v3, v73, v124                               // 00000001A9C4: 7606F949
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[158:159], v[76:77], 0// 00000001A9C8: D3F30046 0202999E
	v_fmac_f32_e32 v4, v74, v124                               // 00000001A9D0: 7608F94A
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[160:161], v[78:79], v[70:73]// 00000001A9D4: D3F30046 051A9DA0
	v_fmac_f32_e32 v5, v75, v124                               // 00000001A9DC: 760AF94B
	s_nop 0                                                    // 00000001A9E0: BF800000
	v_fmac_f32_e32 v10, v80, v124                              // 00000001A9E4: 7614F950
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[154:155], v[66:67], v[70:73]// 00000001A9E8: D3F30046 051A859A
	v_fmac_f32_e32 v11, v81, v124                              // 00000001A9F0: 7616F951
	v_mfma_f32_16x16x32_fp8_fp8 v[72:75], v[156:157], v[68:69], v[70:73]// 00000001A9F4: D3F30048 051A899C
	v_fmac_f32_e32 v12, v82, v124                              // 00000001A9FC: 7618F952
	v_fmac_f32_e32 v13, v83, v124                              // 00000001AA00: 761AF953
	v_mfma_f32_16x16x32_fp8_fp8 v[80:83], v[134:135], v[76:77], 0// 00000001AA04: D3F30050 02029986
	s_nop 3                                                    // 00000001AA0C: BF800003
	v_fmac_f32_e32 v18, v72, v120                              // 00000001AA10: 7624F148
	v_mfma_f32_16x16x32_fp8_fp8 v[76:79], v[136:137], v[78:79], v[80:83]// 00000001AA14: D3F3004C 05429D88
	v_fmac_f32_e32 v19, v73, v120                              // 00000001AA1C: 7626F149
	v_fmac_f32_e32 v20, v74, v120                              // 00000001AA20: 7628F14A
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[130:131], v[66:67], v[76:79]// 00000001AA24: D3F30046 05328582
	v_fmac_f32_e32 v21, v75, v120                              // 00000001AA2C: 762AF14B
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[132:133], v[68:69], v[70:73]// 00000001AA30: D3F30042 051A8984
	s_nop 6                                                    // 00000001AA38: BF800006
	v_fmac_f32_e32 v26, v66, v120                              // 00000001AA3C: 7634F142
	v_fmac_f32_e32 v27, v67, v120                              // 00000001AA40: 7636F143
	v_fmac_f32_e32 v28, v68, v120                              // 00000001AA44: 7638F144
	v_fmac_f32_e32 v29, v69, v120                              // 00000001AA48: 763AF145
	v_and_b32_e32 v1, 60, v1                                   // 00000001AA4C: 260202BC
	v_lshrrev_b32_e32 v66, 3, v0                               // 00000001AA50: 20840083
	v_lshlrev_b32_e32 v67, 3, v0                               // 00000001AA54: 24860083
	v_and_b32_e32 v67, 56, v67                                 // 00000001AA58: 268686B8
	s_waitcnt lgkmcnt(0)                                       // 00000001AA5C: BF8CC07F
	s_barrier                                                  // 00000001AA60: BF8A0000
	v_lshlrev_b32_e32 v0, 8, v0                                // 00000001AA64: 24000088
	v_and_b32_e32 v0, 0xf00, v0                                // 00000001AA68: 260000FF 00000F00
	v_lshl_or_b32 v1, v1, 2, v0                                // 00000001AA70: D2000001 04010501
	ds_write_b128 v1, v[62:65]                                 // 00000001AA78: D9BE0000 00003E01
	ds_write_b128 v1, v[58:61] offset:4096                     // 00000001AA80: D9BE1000 00003A01
	s_waitcnt lgkmcnt(0)                                       // 00000001AA88: BF8CC07F
	s_barrier                                                  // 00000001AA8C: BF8A0000
	v_lshlrev_b32_e32 v0, 2, v67                               // 00000001AA90: 24008682
	v_lshl_or_b32 v68, v66, 8, v0                              // 00000001AA94: D2000044 04011142
	ds_read_b128 v[62:65], v68                                 // 00000001AA9C: D9FE0000 3E000044
	ds_read_b128 v[58:61], v68 offset:16                       // 00000001AAA4: D9FE0010 3A000044
	v_lshl_or_b32 v0, s2, 8, v67                               // 00000001AAAC: D2000000 050D1002
	v_lshl_or_b32 v69, s3, 6, v66                              // 00000001AAB4: D2000045 05090C03
	v_mad_u64_u32 v[66:67], s[0:1], v69, s14, v[0:1]           // 00000001AABC: D1E80042 04001D45
	s_waitcnt lgkmcnt(0)                                       // 00000001AAC4: BF8CC07F
	v_bfe_u32 v76, v60, 16, 1                                  // 00000001AAC8: D1C8004C 0205213C
	v_bfe_u32 v75, v61, 16, 1                                  // 00000001AAD0: D1C8004B 0205213D
	v_bfe_u32 v74, v58, 16, 1                                  // 00000001AAD8: D1C8004A 0205213A
	v_bfe_u32 v73, v59, 16, 1                                  // 00000001AAE0: D1C80049 0205213B
	v_bfe_u32 v72, v64, 16, 1                                  // 00000001AAE8: D1C80048 02052140
	v_bfe_u32 v71, v65, 16, 1                                  // 00000001AAF0: D1C80047 02052141
	v_bfe_u32 v70, v62, 16, 1                                  // 00000001AAF8: D1C80046 0205213E
	v_bfe_u32 v67, v63, 16, 1                                  // 00000001AB00: D1C80043 0205213F
	s_movk_i32 s16, 0x7fff                                     // 00000001AB08: B0107FFF
	v_add3_u32 v67, v63, v67, s16                              // 00000001AB0C: D1FF0043 0042873F
	v_add3_u32 v70, v62, v70, s16                              // 00000001AB14: D1FF0046 00428D3E
	v_add3_u32 v71, v65, v71, s16                              // 00000001AB1C: D1FF0047 00428F41
	v_add3_u32 v72, v64, v72, s16                              // 00000001AB24: D1FF0048 00429140
	v_add3_u32 v73, v59, v73, s16                              // 00000001AB2C: D1FF0049 0042933B
	v_add3_u32 v74, v58, v74, s16                              // 00000001AB34: D1FF004A 0042953A
	v_add3_u32 v75, v61, v75, s16                              // 00000001AB3C: D1FF004B 0042973D
	v_add3_u32 v76, v60, v76, s16                              // 00000001AB44: D1FF004C 0042993C
	v_lshrrev_b32_e32 v77, 16, v76                             // 00000001AB4C: 209A9890
	v_lshrrev_b32_e32 v76, 16, v75                             // 00000001AB50: 20989690
	v_lshrrev_b32_e32 v75, 16, v74                             // 00000001AB54: 20969490
	v_lshrrev_b32_e32 v74, 16, v73                             // 00000001AB58: 20949290
	v_lshrrev_b32_e32 v73, 16, v72                             // 00000001AB5C: 20929090
	v_lshrrev_b32_e32 v72, 16, v71                             // 00000001AB60: 20908E90
	v_lshrrev_b32_e32 v71, 16, v70                             // 00000001AB64: 208E8C90
	v_lshrrev_b32_e32 v70, 16, v67                             // 00000001AB68: 208C8690
	v_mov_b32_e32 v67, 0x7fc0                                  // 00000001AB6C: 7E8602FF 00007FC0
	v_cmp_o_f32_e32 vcc, v60, v60                              // 00000001AB74: 7C8E793C
	s_nop 1                                                    // 00000001AB78: BF800001
	v_cndmask_b32_e32 v60, v67, v77, vcc                       // 00000001AB7C: 00789B43
	v_cmp_o_f32_e32 vcc, v61, v61                              // 00000001AB80: 7C8E7B3D
	s_nop 1                                                    // 00000001AB84: BF800001
	v_cndmask_b32_e32 v61, v67, v76, vcc                       // 00000001AB88: 007A9943
	s_mov_b32 s15, 0x5040100                                   // 00000001AB8C: BE8F00FF 05040100
	v_perm_b32 v61, v61, v60, s15                              // 00000001AB94: D1ED003D 003E793D
	v_cmp_o_f32_e32 vcc, v58, v58                              // 00000001AB9C: 7C8E753A
	s_nop 1                                                    // 00000001ABA0: BF800001
	v_cndmask_b32_e32 v58, v67, v75, vcc                       // 00000001ABA4: 00749743
	v_cmp_o_f32_e32 vcc, v59, v59                              // 00000001ABA8: 7C8E773B
	s_nop 1                                                    // 00000001ABAC: BF800001
	v_cndmask_b32_e32 v59, v67, v74, vcc                       // 00000001ABB0: 00769543
	v_perm_b32 v60, v59, v58, s15                              // 00000001ABB4: D1ED003C 003E753B
	v_cmp_o_f32_e32 vcc, v64, v64                              // 00000001ABBC: 7C8E8140
	s_nop 1                                                    // 00000001ABC0: BF800001
	v_cndmask_b32_e32 v58, v67, v73, vcc                       // 00000001ABC4: 00749343
	v_cmp_o_f32_e32 vcc, v65, v65                              // 00000001ABC8: 7C8E8341
	s_nop 1                                                    // 00000001ABCC: BF800001
	v_cndmask_b32_e32 v59, v67, v72, vcc                       // 00000001ABD0: 00769143
	v_perm_b32 v59, v59, v58, s15                              // 00000001ABD4: D1ED003B 003E753B
	v_cmp_o_f32_e32 vcc, v62, v62                              // 00000001ABDC: 7C8E7D3E
	s_nop 1                                                    // 00000001ABE0: BF800001
	v_cndmask_b32_e32 v58, v67, v71, vcc                       // 00000001ABE4: 00748F43
	v_cmp_o_f32_e32 vcc, v63, v63                              // 00000001ABE8: 7C8E7F3F
	s_nop 1                                                    // 00000001ABEC: BF800001
	v_cndmask_b32_e32 v62, v67, v70, vcc                       // 00000001ABF0: 007C8D43
	v_perm_b32 v58, v62, v58, s15                              // 00000001ABF4: D1ED003A 003E753E
	v_cmp_gt_i32_e64 s[0:1], s13, v0                           // 00000001ABFC: D0C40000 0002000D
	v_cmp_gt_i32_e64 s[2:3], s12, v69                          // 00000001AC04: D0C40002 00028A0C
	s_lshl_b32 s10, s4, 1                                      // 00000001AC0C: 8E0A8104
	s_and_b32 s9, s9, 0xffff                                   // 00000001AC10: 8609FF09 0000FFFF
	s_mov_b32 s11, 0x20000                                     // 00000001AC18: BE8B00FF 00020000
	v_lshlrev_b32_e32 v63, 1, v66                              // 00000001AC20: 247E8481
	v_bfrev_b32_e32 v62, 1                                     // 00000001AC24: 7E7C5881
	s_and_b64 s[4:5], s[2:3], s[0:1]                           // 00000001AC28: 86840002
	v_cndmask_b32_e64 v64, v62, 0, s[4:5]                      // 00000001AC2C: D1000040 0011013E
	v_add_u32_e32 v64, v64, v63                                // 00000001AC34: 68807F40
	buffer_store_dwordx4 v[58:61], v64, s[8:11], 0 offen       // 00000001AC38: E07C1000 80023A40
	s_waitcnt lgkmcnt(0)                                       // 00000001AC40: BF8CC07F
	s_barrier                                                  // 00000001AC44: BF8A0000
	ds_write_b128 v1, v[54:57]                                 // 00000001AC48: D9BE0000 00003601
	ds_write_b128 v1, v[50:53] offset:4096                     // 00000001AC50: D9BE1000 00003201
	s_waitcnt lgkmcnt(0)                                       // 00000001AC58: BF8CC07F
	s_barrier                                                  // 00000001AC5C: BF8A0000
	ds_read_b128 v[50:53], v68 offset:16                       // 00000001AC60: D9FE0010 32000044
	ds_read_b128 v[54:57], v68                                 // 00000001AC68: D9FE0000 36000044
	v_or_b32_e32 v58, 64, v0                                   // 00000001AC70: 287400C0
	s_waitcnt lgkmcnt(1)                                       // 00000001AC74: BF8CC17F
	v_bfe_u32 v72, v52, 16, 1                                  // 00000001AC78: D1C80048 02052134
	v_bfe_u32 v71, v53, 16, 1                                  // 00000001AC80: D1C80047 02052135
	v_bfe_u32 v70, v50, 16, 1                                  // 00000001AC88: D1C80046 02052132
	v_bfe_u32 v65, v51, 16, 1                                  // 00000001AC90: D1C80041 02052133
	s_waitcnt lgkmcnt(0)                                       // 00000001AC98: BF8CC07F
	v_bfe_u32 v64, v56, 16, 1                                  // 00000001AC9C: D1C80040 02052138
	v_bfe_u32 v61, v57, 16, 1                                  // 00000001ACA4: D1C8003D 02052139
	v_bfe_u32 v60, v54, 16, 1                                  // 00000001ACAC: D1C8003C 02052136
	v_bfe_u32 v59, v55, 16, 1                                  // 00000001ACB4: D1C8003B 02052137
	v_add3_u32 v59, v55, v59, s16                              // 00000001ACBC: D1FF003B 00427737
	v_add3_u32 v60, v54, v60, s16                              // 00000001ACC4: D1FF003C 00427936
	v_add3_u32 v61, v57, v61, s16                              // 00000001ACCC: D1FF003D 00427B39
	v_add3_u32 v64, v56, v64, s16                              // 00000001ACD4: D1FF0040 00428138
	v_add3_u32 v65, v51, v65, s16                              // 00000001ACDC: D1FF0041 00428333
	v_add3_u32 v70, v50, v70, s16                              // 00000001ACE4: D1FF0046 00428D32
	v_add3_u32 v71, v53, v71, s16                              // 00000001ACEC: D1FF0047 00428F35
	v_add3_u32 v72, v52, v72, s16                              // 00000001ACF4: D1FF0048 00429134
	v_lshrrev_b32_e32 v72, 16, v72                             // 00000001ACFC: 20909090
	v_lshrrev_b32_e32 v71, 16, v71                             // 00000001AD00: 208E8E90
	v_lshrrev_b32_e32 v70, 16, v70                             // 00000001AD04: 208C8C90
	v_lshrrev_b32_e32 v65, 16, v65                             // 00000001AD08: 20828290
	v_lshrrev_b32_e32 v64, 16, v64                             // 00000001AD0C: 20808090
	v_lshrrev_b32_e32 v61, 16, v61                             // 00000001AD10: 207A7A90
	v_lshrrev_b32_e32 v60, 16, v60                             // 00000001AD14: 20787890
	v_lshrrev_b32_e32 v59, 16, v59                             // 00000001AD18: 20767690
	v_cmp_o_f32_e32 vcc, v52, v52                              // 00000001AD1C: 7C8E6934
	s_nop 1                                                    // 00000001AD20: BF800001
	v_cndmask_b32_e32 v52, v67, v72, vcc                       // 00000001AD24: 00689143
	v_cmp_o_f32_e32 vcc, v53, v53                              // 00000001AD28: 7C8E6B35
	s_nop 1                                                    // 00000001AD2C: BF800001
	v_cndmask_b32_e32 v53, v67, v71, vcc                       // 00000001AD30: 006A8F43
	v_perm_b32 v53, v53, v52, s15                              // 00000001AD34: D1ED0035 003E6935
	v_cmp_o_f32_e32 vcc, v50, v50                              // 00000001AD3C: 7C8E6532
	s_nop 1                                                    // 00000001AD40: BF800001
	v_cndmask_b32_e32 v50, v67, v70, vcc                       // 00000001AD44: 00648D43
	v_cmp_o_f32_e32 vcc, v51, v51                              // 00000001AD48: 7C8E6733
	s_nop 1                                                    // 00000001AD4C: BF800001
	v_cndmask_b32_e32 v51, v67, v65, vcc                       // 00000001AD50: 00668343
	v_perm_b32 v52, v51, v50, s15                              // 00000001AD54: D1ED0034 003E6533
	v_cmp_o_f32_e32 vcc, v56, v56                              // 00000001AD5C: 7C8E7138
	s_nop 1                                                    // 00000001AD60: BF800001
	v_cndmask_b32_e32 v50, v67, v64, vcc                       // 00000001AD64: 00648143
	v_cmp_o_f32_e32 vcc, v57, v57                              // 00000001AD68: 7C8E7339
	s_nop 1                                                    // 00000001AD6C: BF800001
	v_cndmask_b32_e32 v51, v67, v61, vcc                       // 00000001AD70: 00667B43
	v_perm_b32 v51, v51, v50, s15                              // 00000001AD74: D1ED0033 003E6533
	v_cmp_o_f32_e32 vcc, v54, v54                              // 00000001AD7C: 7C8E6D36
	s_nop 1                                                    // 00000001AD80: BF800001
	v_cndmask_b32_e32 v50, v67, v60, vcc                       // 00000001AD84: 00647943
	v_cmp_o_f32_e32 vcc, v55, v55                              // 00000001AD88: 7C8E6F37
	s_nop 1                                                    // 00000001AD8C: BF800001
	v_cndmask_b32_e32 v54, v67, v59, vcc                       // 00000001AD90: 006C7743
	v_perm_b32 v50, v54, v50, s15                              // 00000001AD94: D1ED0032 003E6536
	v_cmp_gt_i32_e32 vcc, s13, v58                             // 00000001AD9C: 7D88740D
	s_and_b64 s[4:5], s[2:3], vcc                              // 00000001ADA0: 86846A02
	v_cndmask_b32_e64 v54, v62, 0, s[4:5]                      // 00000001ADA4: D1000036 0011013E
	v_add_u32_e32 v54, v63, v54                                // 00000001ADAC: 686C6D3F
	buffer_store_dwordx4 v[50:53], v54, s[8:11], 0 offen offset:128// 00000001ADB0: E07C1080 80023236
	s_waitcnt lgkmcnt(0)                                       // 00000001ADB8: BF8CC07F
	s_barrier                                                  // 00000001ADBC: BF8A0000
	ds_write_b128 v1, v[46:49]                                 // 00000001ADC0: D9BE0000 00002E01
	ds_write_b128 v1, v[42:45] offset:4096                     // 00000001ADC8: D9BE1000 00002A01
	s_waitcnt lgkmcnt(0)                                       // 00000001ADD0: BF8CC07F
	s_barrier                                                  // 00000001ADD4: BF8A0000
	ds_read_b128 v[42:45], v68 offset:16                       // 00000001ADD8: D9FE0010 2A000044
	ds_read_b128 v[46:49], v68                                 // 00000001ADE0: D9FE0000 2E000044
	v_or_b32_e32 v50, 0x80, v0                                 // 00000001ADE8: 286400FF 00000080
	s_waitcnt lgkmcnt(1)                                       // 00000001ADF0: BF8CC17F
	v_bfe_u32 v58, v44, 16, 1                                  // 00000001ADF4: D1C8003A 0205212C
	v_bfe_u32 v57, v45, 16, 1                                  // 00000001ADFC: D1C80039 0205212D
	v_bfe_u32 v56, v42, 16, 1                                  // 00000001AE04: D1C80038 0205212A
	v_bfe_u32 v55, v43, 16, 1                                  // 00000001AE0C: D1C80037 0205212B
	s_waitcnt lgkmcnt(0)                                       // 00000001AE14: BF8CC07F
	v_bfe_u32 v54, v48, 16, 1                                  // 00000001AE18: D1C80036 02052130
	v_bfe_u32 v53, v49, 16, 1                                  // 00000001AE20: D1C80035 02052131
	v_bfe_u32 v52, v46, 16, 1                                  // 00000001AE28: D1C80034 0205212E
	v_bfe_u32 v51, v47, 16, 1                                  // 00000001AE30: D1C80033 0205212F
	v_add3_u32 v51, v47, v51, s16                              // 00000001AE38: D1FF0033 0042672F
	v_add3_u32 v52, v46, v52, s16                              // 00000001AE40: D1FF0034 0042692E
	v_add3_u32 v53, v49, v53, s16                              // 00000001AE48: D1FF0035 00426B31
	v_add3_u32 v54, v48, v54, s16                              // 00000001AE50: D1FF0036 00426D30
	v_add3_u32 v55, v43, v55, s16                              // 00000001AE58: D1FF0037 00426F2B
	v_add3_u32 v56, v42, v56, s16                              // 00000001AE60: D1FF0038 0042712A
	v_add3_u32 v57, v45, v57, s16                              // 00000001AE68: D1FF0039 0042732D
	v_add3_u32 v58, v44, v58, s16                              // 00000001AE70: D1FF003A 0042752C
	v_lshrrev_b32_e32 v58, 16, v58                             // 00000001AE78: 20747490
	v_lshrrev_b32_e32 v57, 16, v57                             // 00000001AE7C: 20727290
	v_lshrrev_b32_e32 v56, 16, v56                             // 00000001AE80: 20707090
	v_lshrrev_b32_e32 v55, 16, v55                             // 00000001AE84: 206E6E90
	v_lshrrev_b32_e32 v54, 16, v54                             // 00000001AE88: 206C6C90
	v_lshrrev_b32_e32 v53, 16, v53                             // 00000001AE8C: 206A6A90
	v_lshrrev_b32_e32 v52, 16, v52                             // 00000001AE90: 20686890
	v_lshrrev_b32_e32 v51, 16, v51                             // 00000001AE94: 20666690
	v_cmp_o_f32_e64 s[4:5], v44, v44                           // 00000001AE98: D0470004 0002592C
	s_nop 1                                                    // 00000001AEA0: BF800001
	v_cndmask_b32_e64 v44, v67, v58, s[4:5]                    // 00000001AEA4: D100002C 00127543
	v_cmp_o_f32_e64 s[4:5], v45, v45                           // 00000001AEAC: D0470004 00025B2D
	s_nop 1                                                    // 00000001AEB4: BF800001
	v_cndmask_b32_e64 v45, v67, v57, s[4:5]                    // 00000001AEB8: D100002D 00127343
	v_perm_b32 v45, v45, v44, s15                              // 00000001AEC0: D1ED002D 003E592D
	v_cmp_o_f32_e64 s[4:5], v42, v42                           // 00000001AEC8: D0470004 0002552A
	s_nop 1                                                    // 00000001AED0: BF800001
	v_cndmask_b32_e64 v42, v67, v56, s[4:5]                    // 00000001AED4: D100002A 00127143
	v_cmp_o_f32_e64 s[4:5], v43, v43                           // 00000001AEDC: D0470004 0002572B
	s_nop 1                                                    // 00000001AEE4: BF800001
	v_cndmask_b32_e64 v43, v67, v55, s[4:5]                    // 00000001AEE8: D100002B 00126F43
	v_perm_b32 v44, v43, v42, s15                              // 00000001AEF0: D1ED002C 003E552B
	v_cmp_o_f32_e64 s[4:5], v48, v48                           // 00000001AEF8: D0470004 00026130
	s_nop 1                                                    // 00000001AF00: BF800001
	v_cndmask_b32_e64 v42, v67, v54, s[4:5]                    // 00000001AF04: D100002A 00126D43
	v_cmp_o_f32_e64 s[4:5], v49, v49                           // 00000001AF0C: D0470004 00026331
	s_nop 1                                                    // 00000001AF14: BF800001
	v_cndmask_b32_e64 v43, v67, v53, s[4:5]                    // 00000001AF18: D100002B 00126B43
	v_perm_b32 v43, v43, v42, s15                              // 00000001AF20: D1ED002B 003E552B
	v_cmp_o_f32_e64 s[4:5], v46, v46                           // 00000001AF28: D0470004 00025D2E
	s_nop 1                                                    // 00000001AF30: BF800001
	v_cndmask_b32_e64 v42, v67, v52, s[4:5]                    // 00000001AF34: D100002A 00126943
	v_cmp_o_f32_e64 s[4:5], v47, v47                           // 00000001AF3C: D0470004 00025F2F
	s_nop 1                                                    // 00000001AF44: BF800001
	v_cndmask_b32_e64 v46, v67, v51, s[4:5]                    // 00000001AF48: D100002E 00126743
	v_perm_b32 v42, v46, v42, s15                              // 00000001AF50: D1ED002A 003E552E
	v_cmp_gt_i32_e64 s[4:5], s13, v50                          // 00000001AF58: D0C40004 0002640D
	s_and_b64 s[6:7], s[2:3], s[4:5]                           // 00000001AF60: 86860402
	v_cndmask_b32_e64 v46, v62, 0, s[6:7]                      // 00000001AF64: D100002E 0019013E
	v_add_u32_e32 v46, v63, v46                                // 00000001AF6C: 685C5D3F
	buffer_store_dwordx4 v[42:45], v46, s[8:11], 0 offen offset:256// 00000001AF70: E07C1100 80022A2E
	s_waitcnt lgkmcnt(0)                                       // 00000001AF78: BF8CC07F
	s_barrier                                                  // 00000001AF7C: BF8A0000
	ds_write_b128 v1, v[38:41]                                 // 00000001AF80: D9BE0000 00002601
	ds_write_b128 v1, v[34:37] offset:4096                     // 00000001AF88: D9BE1000 00002201
	s_waitcnt lgkmcnt(0)                                       // 00000001AF90: BF8CC07F
	s_barrier                                                  // 00000001AF94: BF8A0000
	ds_read_b128 v[34:37], v68 offset:16                       // 00000001AF98: D9FE0010 22000044
	ds_read_b128 v[38:41], v68                                 // 00000001AFA0: D9FE0000 26000044
	v_or_b32_e32 v42, 0xc0, v0                                 // 00000001AFA8: 285400FF 000000C0
	v_add_u32_e32 v0, 0xc0, v66                                // 00000001AFB0: 680084FF 000000C0
	s_waitcnt lgkmcnt(1)                                       // 00000001AFB8: BF8CC17F
	v_bfe_u32 v50, v36, 16, 1                                  // 00000001AFBC: D1C80032 02052124
	v_bfe_u32 v49, v37, 16, 1                                  // 00000001AFC4: D1C80031 02052125
	v_bfe_u32 v48, v34, 16, 1                                  // 00000001AFCC: D1C80030 02052122
	v_bfe_u32 v47, v35, 16, 1                                  // 00000001AFD4: D1C8002F 02052123
	s_waitcnt lgkmcnt(0)                                       // 00000001AFDC: BF8CC07F
	v_bfe_u32 v46, v40, 16, 1                                  // 00000001AFE0: D1C8002E 02052128
	v_bfe_u32 v45, v41, 16, 1                                  // 00000001AFE8: D1C8002D 02052129
	v_bfe_u32 v44, v38, 16, 1                                  // 00000001AFF0: D1C8002C 02052126
	v_bfe_u32 v43, v39, 16, 1                                  // 00000001AFF8: D1C8002B 02052127
	v_add3_u32 v43, v39, v43, s16                              // 00000001B000: D1FF002B 00425727
	v_add3_u32 v44, v38, v44, s16                              // 00000001B008: D1FF002C 00425926
	v_add3_u32 v45, v41, v45, s16                              // 00000001B010: D1FF002D 00425B29
	v_add3_u32 v46, v40, v46, s16                              // 00000001B018: D1FF002E 00425D28
	v_add3_u32 v47, v35, v47, s16                              // 00000001B020: D1FF002F 00425F23
	v_add3_u32 v48, v34, v48, s16                              // 00000001B028: D1FF0030 00426122
	v_add3_u32 v49, v37, v49, s16                              // 00000001B030: D1FF0031 00426325
	v_add3_u32 v50, v36, v50, s16                              // 00000001B038: D1FF0032 00426524
	v_lshrrev_b32_e32 v50, 16, v50                             // 00000001B040: 20646490
	v_lshrrev_b32_e32 v49, 16, v49                             // 00000001B044: 20626290
	v_lshrrev_b32_e32 v48, 16, v48                             // 00000001B048: 20606090
	v_lshrrev_b32_e32 v47, 16, v47                             // 00000001B04C: 205E5E90
	v_lshrrev_b32_e32 v46, 16, v46                             // 00000001B050: 205C5C90
	v_lshrrev_b32_e32 v45, 16, v45                             // 00000001B054: 205A5A90
	v_lshrrev_b32_e32 v44, 16, v44                             // 00000001B058: 20585890
	v_lshrrev_b32_e32 v43, 16, v43                             // 00000001B05C: 20565690
	v_cmp_o_f32_e64 s[6:7], v36, v36                           // 00000001B060: D0470006 00024924
	s_nop 1                                                    // 00000001B068: BF800001
	v_cndmask_b32_e64 v36, v67, v50, s[6:7]                    // 00000001B06C: D1000024 001A6543
	v_cmp_o_f32_e64 s[6:7], v37, v37                           // 00000001B074: D0470006 00024B25
	s_nop 1                                                    // 00000001B07C: BF800001
	v_cndmask_b32_e64 v37, v67, v49, s[6:7]                    // 00000001B080: D1000025 001A6343
	v_perm_b32 v37, v37, v36, s15                              // 00000001B088: D1ED0025 003E4925
	v_cmp_o_f32_e64 s[6:7], v34, v34                           // 00000001B090: D0470006 00024522
	s_nop 1                                                    // 00000001B098: BF800001
	v_cndmask_b32_e64 v34, v67, v48, s[6:7]                    // 00000001B09C: D1000022 001A6143
	v_cmp_o_f32_e64 s[6:7], v35, v35                           // 00000001B0A4: D0470006 00024723
	s_nop 1                                                    // 00000001B0AC: BF800001
	v_cndmask_b32_e64 v35, v67, v47, s[6:7]                    // 00000001B0B0: D1000023 001A5F43
	v_perm_b32 v36, v35, v34, s15                              // 00000001B0B8: D1ED0024 003E4523
	v_cmp_o_f32_e64 s[6:7], v40, v40                           // 00000001B0C0: D0470006 00025128
	s_nop 1                                                    // 00000001B0C8: BF800001
	v_cndmask_b32_e64 v34, v67, v46, s[6:7]                    // 00000001B0CC: D1000022 001A5D43
	v_cmp_o_f32_e64 s[6:7], v41, v41                           // 00000001B0D4: D0470006 00025329
	s_nop 1                                                    // 00000001B0DC: BF800001
	v_cndmask_b32_e64 v35, v67, v45, s[6:7]                    // 00000001B0E0: D1000023 001A5B43
	v_perm_b32 v35, v35, v34, s15                              // 00000001B0E8: D1ED0023 003E4523
	v_cmp_o_f32_e64 s[6:7], v38, v38                           // 00000001B0F0: D0470006 00024D26
	s_nop 1                                                    // 00000001B0F8: BF800001
	v_cndmask_b32_e64 v34, v67, v44, s[6:7]                    // 00000001B0FC: D1000022 001A5943
	v_cmp_o_f32_e64 s[6:7], v39, v39                           // 00000001B104: D0470006 00024F27
	s_nop 1                                                    // 00000001B10C: BF800001
	v_cndmask_b32_e64 v38, v67, v43, s[6:7]                    // 00000001B110: D1000026 001A5743
	v_perm_b32 v34, v38, v34, s15                              // 00000001B118: D1ED0022 003E4526
	v_cmp_gt_i32_e64 s[6:7], s13, v42                          // 00000001B120: D0C40006 0002540D
	s_and_b64 s[2:3], s[2:3], s[6:7]                           // 00000001B128: 86820602
	v_cndmask_b32_e64 v38, v62, 0, s[2:3]                      // 00000001B12C: D1000026 0009013E
	v_lshl_add_u32 v38, v0, 1, v38                             // 00000001B134: D1FD0026 04990300
	buffer_store_dwordx4 v[34:37], v38, s[8:11], 0 offen       // 00000001B13C: E07C1000 80022226
	s_waitcnt lgkmcnt(0)                                       // 00000001B144: BF8CC07F
	s_barrier                                                  // 00000001B148: BF8A0000
	ds_write_b128 v1, v[30:33]                                 // 00000001B14C: D9BE0000 00001E01
	ds_write_b128 v1, v[26:29] offset:4096                     // 00000001B154: D9BE1000 00001A01
	s_waitcnt lgkmcnt(0)                                       // 00000001B15C: BF8CC07F
	s_barrier                                                  // 00000001B160: BF8A0000
	ds_read_b128 v[26:29], v68 offset:16                       // 00000001B164: D9FE0010 1A000044
	ds_read_b128 v[30:33], v68                                 // 00000001B16C: D9FE0000 1E000044
	v_or_b32_e32 v34, 32, v69                                  // 00000001B174: 28448AA0
	s_lshl_b32 s13, s14, 5                                     // 00000001B178: 8E0D850E
	s_waitcnt lgkmcnt(1)                                       // 00000001B17C: BF8CC17F
	v_bfe_u32 v42, v28, 16, 1                                  // 00000001B180: D1C8002A 0205211C
	v_bfe_u32 v41, v29, 16, 1                                  // 00000001B188: D1C80029 0205211D
	v_bfe_u32 v40, v26, 16, 1                                  // 00000001B190: D1C80028 0205211A
	v_bfe_u32 v39, v27, 16, 1                                  // 00000001B198: D1C80027 0205211B
	s_waitcnt lgkmcnt(0)                                       // 00000001B1A0: BF8CC07F
	v_bfe_u32 v38, v32, 16, 1                                  // 00000001B1A4: D1C80026 02052120
	v_bfe_u32 v37, v33, 16, 1                                  // 00000001B1AC: D1C80025 02052121
	v_bfe_u32 v36, v30, 16, 1                                  // 00000001B1B4: D1C80024 0205211E
	v_bfe_u32 v35, v31, 16, 1                                  // 00000001B1BC: D1C80023 0205211F
	v_add3_u32 v35, v31, v35, s16                              // 00000001B1C4: D1FF0023 0042471F
	v_add3_u32 v36, v30, v36, s16                              // 00000001B1CC: D1FF0024 0042491E
	v_add3_u32 v37, v33, v37, s16                              // 00000001B1D4: D1FF0025 00424B21
	v_add3_u32 v38, v32, v38, s16                              // 00000001B1DC: D1FF0026 00424D20
	v_add3_u32 v39, v27, v39, s16                              // 00000001B1E4: D1FF0027 00424F1B
	v_add3_u32 v40, v26, v40, s16                              // 00000001B1EC: D1FF0028 0042511A
	v_add3_u32 v41, v29, v41, s16                              // 00000001B1F4: D1FF0029 0042531D
	v_add3_u32 v42, v28, v42, s16                              // 00000001B1FC: D1FF002A 0042551C
	v_lshrrev_b32_e32 v42, 16, v42                             // 00000001B204: 20545490
	v_lshrrev_b32_e32 v41, 16, v41                             // 00000001B208: 20525290
	v_lshrrev_b32_e32 v40, 16, v40                             // 00000001B20C: 20505090
	v_lshrrev_b32_e32 v39, 16, v39                             // 00000001B210: 204E4E90
	v_lshrrev_b32_e32 v38, 16, v38                             // 00000001B214: 204C4C90
	v_lshrrev_b32_e32 v37, 16, v37                             // 00000001B218: 204A4A90
	v_lshrrev_b32_e32 v36, 16, v36                             // 00000001B21C: 20484890
	v_lshrrev_b32_e32 v35, 16, v35                             // 00000001B220: 20464690
	v_cmp_o_f32_e64 s[2:3], v28, v28                           // 00000001B224: D0470002 0002391C
	s_nop 1                                                    // 00000001B22C: BF800001
	v_cndmask_b32_e64 v28, v67, v42, s[2:3]                    // 00000001B230: D100001C 000A5543
	v_cmp_o_f32_e64 s[2:3], v29, v29                           // 00000001B238: D0470002 00023B1D
	s_nop 1                                                    // 00000001B240: BF800001
	v_cndmask_b32_e64 v29, v67, v41, s[2:3]                    // 00000001B244: D100001D 000A5343
	v_perm_b32 v29, v29, v28, s15                              // 00000001B24C: D1ED001D 003E391D
	v_cmp_o_f32_e64 s[2:3], v26, v26                           // 00000001B254: D0470002 0002351A
	s_nop 1                                                    // 00000001B25C: BF800001
	v_cndmask_b32_e64 v26, v67, v40, s[2:3]                    // 00000001B260: D100001A 000A5143
	v_cmp_o_f32_e64 s[2:3], v27, v27                           // 00000001B268: D0470002 0002371B
	s_nop 1                                                    // 00000001B270: BF800001
	v_cndmask_b32_e64 v27, v67, v39, s[2:3]                    // 00000001B274: D100001B 000A4F43
	v_perm_b32 v28, v27, v26, s15                              // 00000001B27C: D1ED001C 003E351B
	v_cmp_o_f32_e64 s[2:3], v32, v32                           // 00000001B284: D0470002 00024120
	s_nop 1                                                    // 00000001B28C: BF800001
	v_cndmask_b32_e64 v26, v67, v38, s[2:3]                    // 00000001B290: D100001A 000A4D43
	v_cmp_o_f32_e64 s[2:3], v33, v33                           // 00000001B298: D0470002 00024321
	s_nop 1                                                    // 00000001B2A0: BF800001
	v_cndmask_b32_e64 v27, v67, v37, s[2:3]                    // 00000001B2A4: D100001B 000A4B43
	v_perm_b32 v27, v27, v26, s15                              // 00000001B2AC: D1ED001B 003E351B
	v_cmp_o_f32_e64 s[2:3], v30, v30                           // 00000001B2B4: D0470002 00023D1E
	s_nop 1                                                    // 00000001B2BC: BF800001
	v_cndmask_b32_e64 v26, v67, v36, s[2:3]                    // 00000001B2C0: D100001A 000A4943
	v_cmp_o_f32_e64 s[2:3], v31, v31                           // 00000001B2C8: D0470002 00023F1F
	s_nop 1                                                    // 00000001B2D0: BF800001
	v_cndmask_b32_e64 v30, v67, v35, s[2:3]                    // 00000001B2D4: D100001E 000A4743
	v_perm_b32 v26, v30, v26, s15                              // 00000001B2DC: D1ED001A 003E351E
	v_cmp_gt_i32_e64 s[2:3], s12, v34                          // 00000001B2E4: D0C40002 0002440C
	v_add_lshl_u32 v0, v0, s13, 1                              // 00000001B2EC: D1FE0000 02041B00
	s_and_b64 s[6:7], s[2:3], s[6:7]                           // 00000001B2F4: 86860602
	v_cndmask_b32_e64 v30, v62, 0, s[6:7]                      // 00000001B2F8: D100001E 0019013E
	v_add_u32_e32 v30, v0, v30                                 // 00000001B300: 683C3D00
	buffer_store_dwordx4 v[26:29], v30, s[8:11], 0 offen       // 00000001B304: E07C1000 80021A1E
	s_waitcnt lgkmcnt(0)                                       // 00000001B30C: BF8CC07F
	s_barrier                                                  // 00000001B310: BF8A0000
	ds_write_b128 v1, v[22:25]                                 // 00000001B314: D9BE0000 00001601
	ds_write_b128 v1, v[18:21] offset:4096                     // 00000001B31C: D9BE1000 00001201
	s_waitcnt lgkmcnt(0)                                       // 00000001B324: BF8CC07F
	s_barrier                                                  // 00000001B328: BF8A0000
	ds_read_b128 v[18:21], v68 offset:16                       // 00000001B32C: D9FE0010 12000044
	ds_read_b128 v[22:25], v68                                 // 00000001B334: D9FE0000 16000044
	s_waitcnt lgkmcnt(1)                                       // 00000001B33C: BF8CC17F
	v_bfe_u32 v33, v20, 16, 1                                  // 00000001B340: D1C80021 02052114
	v_bfe_u32 v32, v21, 16, 1                                  // 00000001B348: D1C80020 02052115
	v_bfe_u32 v31, v18, 16, 1                                  // 00000001B350: D1C8001F 02052112
	v_bfe_u32 v30, v19, 16, 1                                  // 00000001B358: D1C8001E 02052113
	s_waitcnt lgkmcnt(0)                                       // 00000001B360: BF8CC07F
	v_bfe_u32 v29, v24, 16, 1                                  // 00000001B364: D1C8001D 02052118
	v_bfe_u32 v28, v25, 16, 1                                  // 00000001B36C: D1C8001C 02052119
	v_bfe_u32 v27, v22, 16, 1                                  // 00000001B374: D1C8001B 02052116
	v_bfe_u32 v26, v23, 16, 1                                  // 00000001B37C: D1C8001A 02052117
	v_add3_u32 v26, v23, v26, s16                              // 00000001B384: D1FF001A 00423517
	v_add3_u32 v27, v22, v27, s16                              // 00000001B38C: D1FF001B 00423716
	v_add3_u32 v28, v25, v28, s16                              // 00000001B394: D1FF001C 00423919
	v_add3_u32 v29, v24, v29, s16                              // 00000001B39C: D1FF001D 00423B18
	v_add3_u32 v30, v19, v30, s16                              // 00000001B3A4: D1FF001E 00423D13
	v_add3_u32 v31, v18, v31, s16                              // 00000001B3AC: D1FF001F 00423F12
	v_add3_u32 v32, v21, v32, s16                              // 00000001B3B4: D1FF0020 00424115
	v_add3_u32 v33, v20, v33, s16                              // 00000001B3BC: D1FF0021 00424314
	v_lshrrev_b32_e32 v33, 16, v33                             // 00000001B3C4: 20424290
	v_lshrrev_b32_e32 v32, 16, v32                             // 00000001B3C8: 20404090
	v_lshrrev_b32_e32 v31, 16, v31                             // 00000001B3CC: 203E3E90
	v_lshrrev_b32_e32 v30, 16, v30                             // 00000001B3D0: 203C3C90
	v_lshrrev_b32_e32 v29, 16, v29                             // 00000001B3D4: 203A3A90
	v_lshrrev_b32_e32 v28, 16, v28                             // 00000001B3D8: 20383890
	v_lshrrev_b32_e32 v27, 16, v27                             // 00000001B3DC: 20363690
	v_lshrrev_b32_e32 v26, 16, v26                             // 00000001B3E0: 20343490
	v_cmp_o_f32_e64 s[6:7], v20, v20                           // 00000001B3E4: D0470006 00022914
	s_nop 1                                                    // 00000001B3EC: BF800001
	v_cndmask_b32_e64 v20, v67, v33, s[6:7]                    // 00000001B3F0: D1000014 001A4343
	v_cmp_o_f32_e64 s[6:7], v21, v21                           // 00000001B3F8: D0470006 00022B15
	s_nop 1                                                    // 00000001B400: BF800001
	v_cndmask_b32_e64 v21, v67, v32, s[6:7]                    // 00000001B404: D1000015 001A4143
	v_perm_b32 v21, v21, v20, s15                              // 00000001B40C: D1ED0015 003E2915
	v_cmp_o_f32_e64 s[6:7], v18, v18                           // 00000001B414: D0470006 00022512
	s_nop 1                                                    // 00000001B41C: BF800001
	v_cndmask_b32_e64 v18, v67, v31, s[6:7]                    // 00000001B420: D1000012 001A3F43
	v_cmp_o_f32_e64 s[6:7], v19, v19                           // 00000001B428: D0470006 00022713
	s_nop 1                                                    // 00000001B430: BF800001
	v_cndmask_b32_e64 v19, v67, v30, s[6:7]                    // 00000001B434: D1000013 001A3D43
	v_perm_b32 v20, v19, v18, s15                              // 00000001B43C: D1ED0014 003E2513
	v_cmp_o_f32_e64 s[6:7], v24, v24                           // 00000001B444: D0470006 00023118
	s_nop 1                                                    // 00000001B44C: BF800001
	v_cndmask_b32_e64 v18, v67, v29, s[6:7]                    // 00000001B450: D1000012 001A3B43
	v_cmp_o_f32_e64 s[6:7], v25, v25                           // 00000001B458: D0470006 00023319
	s_nop 1                                                    // 00000001B460: BF800001
	v_cndmask_b32_e64 v19, v67, v28, s[6:7]                    // 00000001B464: D1000013 001A3943
	v_perm_b32 v19, v19, v18, s15                              // 00000001B46C: D1ED0013 003E2513
	v_cmp_o_f32_e64 s[6:7], v22, v22                           // 00000001B474: D0470006 00022D16
	s_nop 1                                                    // 00000001B47C: BF800001
	v_cndmask_b32_e64 v18, v67, v27, s[6:7]                    // 00000001B480: D1000012 001A3743
	v_cmp_o_f32_e64 s[6:7], v23, v23                           // 00000001B488: D0470006 00022F17
	s_nop 1                                                    // 00000001B490: BF800001
	v_cndmask_b32_e64 v22, v67, v26, s[6:7]                    // 00000001B494: D1000016 001A3543
	v_perm_b32 v18, v22, v18, s15                              // 00000001B49C: D1ED0012 003E2516
	v_mov_b32_e32 v22, 0x7fffff80                              // 00000001B4A4: 7E2C02FF 7FFFFF80
	v_mov_b32_e32 v23, 0xffffff80                              // 00000001B4AC: 7E2E02FF FFFFFF80
	s_and_b64 s[4:5], s[2:3], s[4:5]                           // 00000001B4B4: 86840402
	v_cndmask_b32_e64 v22, v22, v23, s[4:5]                    // 00000001B4B8: D1000016 00122F16
	v_add_u32_e32 v22, v0, v22                                 // 00000001B4C0: 682C2D00
	buffer_store_dwordx4 v[18:21], v22, s[8:11], 0 offen       // 00000001B4C4: E07C1000 80021216
	s_waitcnt lgkmcnt(0)                                       // 00000001B4CC: BF8CC07F
	s_barrier                                                  // 00000001B4D0: BF8A0000
	ds_write_b128 v1, v[14:17]                                 // 00000001B4D4: D9BE0000 00000E01
	ds_write_b128 v1, v[10:13] offset:4096                     // 00000001B4DC: D9BE1000 00000A01
	s_waitcnt lgkmcnt(0)                                       // 00000001B4E4: BF8CC07F
	s_barrier                                                  // 00000001B4E8: BF8A0000
	ds_read_b128 v[10:13], v68 offset:16                       // 00000001B4EC: D9FE0010 0A000044
	ds_read_b128 v[14:17], v68                                 // 00000001B4F4: D9FE0000 0E000044
	s_waitcnt lgkmcnt(1)                                       // 00000001B4FC: BF8CC17F
	v_bfe_u32 v25, v12, 16, 1                                  // 00000001B500: D1C80019 0205210C
	v_bfe_u32 v24, v13, 16, 1                                  // 00000001B508: D1C80018 0205210D
	v_bfe_u32 v23, v10, 16, 1                                  // 00000001B510: D1C80017 0205210A
	v_bfe_u32 v22, v11, 16, 1                                  // 00000001B518: D1C80016 0205210B
	s_waitcnt lgkmcnt(0)                                       // 00000001B520: BF8CC07F
	v_bfe_u32 v21, v16, 16, 1                                  // 00000001B524: D1C80015 02052110
	v_bfe_u32 v20, v17, 16, 1                                  // 00000001B52C: D1C80014 02052111
	v_bfe_u32 v19, v14, 16, 1                                  // 00000001B534: D1C80013 0205210E
	v_bfe_u32 v18, v15, 16, 1                                  // 00000001B53C: D1C80012 0205210F
	v_add3_u32 v18, v15, v18, s16                              // 00000001B544: D1FF0012 0042250F
	v_add3_u32 v19, v14, v19, s16                              // 00000001B54C: D1FF0013 0042270E
	v_add3_u32 v20, v17, v20, s16                              // 00000001B554: D1FF0014 00422911
	v_add3_u32 v21, v16, v21, s16                              // 00000001B55C: D1FF0015 00422B10
	v_add3_u32 v22, v11, v22, s16                              // 00000001B564: D1FF0016 00422D0B
	v_add3_u32 v23, v10, v23, s16                              // 00000001B56C: D1FF0017 00422F0A
	v_add3_u32 v24, v13, v24, s16                              // 00000001B574: D1FF0018 0042310D
	v_add3_u32 v25, v12, v25, s16                              // 00000001B57C: D1FF0019 0042330C
	v_lshrrev_b32_e32 v25, 16, v25                             // 00000001B584: 20323290
	v_lshrrev_b32_e32 v24, 16, v24                             // 00000001B588: 20303090
	v_lshrrev_b32_e32 v23, 16, v23                             // 00000001B58C: 202E2E90
	v_lshrrev_b32_e32 v22, 16, v22                             // 00000001B590: 202C2C90
	v_lshrrev_b32_e32 v21, 16, v21                             // 00000001B594: 202A2A90
	v_lshrrev_b32_e32 v20, 16, v20                             // 00000001B598: 20282890
	v_lshrrev_b32_e32 v19, 16, v19                             // 00000001B59C: 20262690
	v_lshrrev_b32_e32 v18, 16, v18                             // 00000001B5A0: 20242490
	v_cmp_o_f32_e64 s[4:5], v12, v12                           // 00000001B5A4: D0470004 0002190C
	s_nop 1                                                    // 00000001B5AC: BF800001
	v_cndmask_b32_e64 v12, v67, v25, s[4:5]                    // 00000001B5B0: D100000C 00123343
	v_cmp_o_f32_e64 s[4:5], v13, v13                           // 00000001B5B8: D0470004 00021B0D
	s_nop 1                                                    // 00000001B5C0: BF800001
	v_cndmask_b32_e64 v13, v67, v24, s[4:5]                    // 00000001B5C4: D100000D 00123143
	v_perm_b32 v13, v13, v12, s15                              // 00000001B5CC: D1ED000D 003E190D
	v_cmp_o_f32_e64 s[4:5], v10, v10                           // 00000001B5D4: D0470004 0002150A
	s_nop 1                                                    // 00000001B5DC: BF800001
	v_cndmask_b32_e64 v10, v67, v23, s[4:5]                    // 00000001B5E0: D100000A 00122F43
	v_cmp_o_f32_e64 s[4:5], v11, v11                           // 00000001B5E8: D0470004 0002170B
	s_nop 1                                                    // 00000001B5F0: BF800001
	v_cndmask_b32_e64 v11, v67, v22, s[4:5]                    // 00000001B5F4: D100000B 00122D43
	v_perm_b32 v12, v11, v10, s15                              // 00000001B5FC: D1ED000C 003E150B
	v_cmp_o_f32_e64 s[4:5], v16, v16                           // 00000001B604: D0470004 00022110
	s_nop 1                                                    // 00000001B60C: BF800001
	v_cndmask_b32_e64 v10, v67, v21, s[4:5]                    // 00000001B610: D100000A 00122B43
	v_cmp_o_f32_e64 s[4:5], v17, v17                           // 00000001B618: D0470004 00022311
	s_nop 1                                                    // 00000001B620: BF800001
	v_cndmask_b32_e64 v11, v67, v20, s[4:5]                    // 00000001B624: D100000B 00122943
	v_perm_b32 v11, v11, v10, s15                              // 00000001B62C: D1ED000B 003E150B
	v_cmp_o_f32_e64 s[4:5], v14, v14                           // 00000001B634: D0470004 00021D0E
	s_nop 1                                                    // 00000001B63C: BF800001
	v_cndmask_b32_e64 v10, v67, v19, s[4:5]                    // 00000001B640: D100000A 00122743
	v_cmp_o_f32_e64 s[4:5], v15, v15                           // 00000001B648: D0470004 00021F0F
	s_nop 1                                                    // 00000001B650: BF800001
	v_cndmask_b32_e64 v14, v67, v18, s[4:5]                    // 00000001B654: D100000E 00122543
	v_perm_b32 v10, v14, v10, s15                              // 00000001B65C: D1ED000A 003E150E
	v_mov_b32_e32 v14, 0x7fffff00                              // 00000001B664: 7E1C02FF 7FFFFF00
	v_mov_b32_e32 v15, 0xffffff00                              // 00000001B66C: 7E1E02FF FFFFFF00
	s_and_b64 vcc, s[2:3], vcc                                 // 00000001B674: 86EA6A02
	v_cndmask_b32_e32 v14, v14, v15, vcc                       // 00000001B678: 001C1F0E
	v_add_u32_e32 v0, v0, v14                                  // 00000001B67C: 68001D00
	buffer_store_dwordx4 v[10:13], v0, s[8:11], 0 offen        // 00000001B680: E07C1000 80020A00
	s_waitcnt lgkmcnt(0)                                       // 00000001B688: BF8CC07F
	s_barrier                                                  // 00000001B68C: BF8A0000
	ds_write_b128 v1, v[6:9]                                   // 00000001B690: D9BE0000 00000601
	ds_write_b128 v1, v[2:5] offset:4096                       // 00000001B698: D9BE1000 00000201
	s_waitcnt lgkmcnt(0)                                       // 00000001B6A0: BF8CC07F
	s_barrier                                                  // 00000001B6A4: BF8A0000
	ds_read_b128 v[0:3], v68 offset:16                         // 00000001B6A8: D9FE0010 00000044
	ds_read_b128 v[4:7], v68                                   // 00000001B6B0: D9FE0000 04000044
	v_add_u32_e32 v8, s13, v66                                 // 00000001B6B8: 6810840D
	s_waitcnt lgkmcnt(1)                                       // 00000001B6BC: BF8CC17F
	v_bfe_u32 v16, v2, 16, 1                                   // 00000001B6C0: D1C80010 02052102
	v_bfe_u32 v15, v3, 16, 1                                   // 00000001B6C8: D1C8000F 02052103
	v_bfe_u32 v14, v0, 16, 1                                   // 00000001B6D0: D1C8000E 02052100
	v_bfe_u32 v13, v1, 16, 1                                   // 00000001B6D8: D1C8000D 02052101
	s_waitcnt lgkmcnt(0)                                       // 00000001B6E0: BF8CC07F
	v_bfe_u32 v12, v6, 16, 1                                   // 00000001B6E4: D1C8000C 02052106
	v_bfe_u32 v11, v7, 16, 1                                   // 00000001B6EC: D1C8000B 02052107
	v_bfe_u32 v10, v4, 16, 1                                   // 00000001B6F4: D1C8000A 02052104
	v_bfe_u32 v9, v5, 16, 1                                    // 00000001B6FC: D1C80009 02052105
	v_add3_u32 v9, v5, v9, s16                                 // 00000001B704: D1FF0009 00421305
	v_add3_u32 v10, v4, v10, s16                               // 00000001B70C: D1FF000A 00421504
	v_add3_u32 v11, v7, v11, s16                               // 00000001B714: D1FF000B 00421707
	v_add3_u32 v12, v6, v12, s16                               // 00000001B71C: D1FF000C 00421906
	v_add3_u32 v13, v1, v13, s16                               // 00000001B724: D1FF000D 00421B01
	v_add3_u32 v14, v0, v14, s16                               // 00000001B72C: D1FF000E 00421D00
	v_add3_u32 v15, v3, v15, s16                               // 00000001B734: D1FF000F 00421F03
	v_add3_u32 v16, v2, v16, s16                               // 00000001B73C: D1FF0010 00422102
	v_cmp_o_f32_e32 vcc, v2, v2                                // 00000001B744: 7C8E0502
	s_nop 1                                                    // 00000001B748: BF800001
	v_cndmask_b32_sdwa v2, v67, v16, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B74C: 000420F9 05060643
	v_cmp_o_f32_e32 vcc, v3, v3                                // 00000001B754: 7C8E0703
	s_nop 1                                                    // 00000001B758: BF800001
	v_cndmask_b32_sdwa v3, v67, v15, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B75C: 00061EF9 05060643
	v_perm_b32 v3, v3, v2, s15                                 // 00000001B764: D1ED0003 003E0503
	v_cmp_o_f32_e32 vcc, v0, v0                                // 00000001B76C: 7C8E0100
	s_nop 1                                                    // 00000001B770: BF800001
	v_cndmask_b32_sdwa v0, v67, v14, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B774: 00001CF9 05060643
	v_cmp_o_f32_e32 vcc, v1, v1                                // 00000001B77C: 7C8E0301
	s_nop 1                                                    // 00000001B780: BF800001
	v_cndmask_b32_sdwa v1, v67, v13, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B784: 00021AF9 05060643
	v_perm_b32 v2, v1, v0, s15                                 // 00000001B78C: D1ED0002 003E0101
	v_cmp_o_f32_e32 vcc, v6, v6                                // 00000001B794: 7C8E0D06
	s_nop 1                                                    // 00000001B798: BF800001
	v_cndmask_b32_sdwa v0, v67, v12, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B79C: 000018F9 05060643
	v_cmp_o_f32_e32 vcc, v7, v7                                // 00000001B7A4: 7C8E0F07
	s_nop 1                                                    // 00000001B7A8: BF800001
	v_cndmask_b32_sdwa v1, v67, v11, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B7AC: 000216F9 05060643
	v_perm_b32 v1, v1, v0, s15                                 // 00000001B7B4: D1ED0001 003E0101
	v_cmp_o_f32_e32 vcc, v4, v4                                // 00000001B7BC: 7C8E0904
	s_nop 1                                                    // 00000001B7C0: BF800001
	v_cndmask_b32_sdwa v0, v67, v10, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B7C4: 000014F9 05060643
	v_cmp_o_f32_e32 vcc, v5, v5                                // 00000001B7CC: 7C8E0B05
	s_nop 1                                                    // 00000001B7D0: BF800001
	v_cndmask_b32_sdwa v4, v67, v9, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000001B7D4: 000812F9 05060643
	v_perm_b32 v0, v4, v0, s15                                 // 00000001B7DC: D1ED0000 003E0104
	s_and_b64 s[0:1], s[0:1], s[2:3]                           // 00000001B7E4: 86800200
	v_cndmask_b32_e64 v4, v62, 0, s[0:1]                       // 00000001B7E8: D1000004 0001013E
	v_lshl_add_u32 v4, v8, 1, v4                               // 00000001B7F0: D1FD0004 04110308
	buffer_store_dwordx4 v[0:3], v4, s[8:11], 0 offen          // 00000001B7F8: E07C1000 80020004
	s_endpgm                                                   // 00000001B800: BF810000
		...
