
analysis/isa/module_gemm_a8w8_blockscale_bpreshuffle_22.hsaco:	file format elf64-amdgpu

Disassembly of section .text:

000000000000cb00 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE>:
	s_load_dwordx4 s[8:11], s[0:1], 0x10                       // 00000000CB00: C00A0200 00000010
	s_load_dword s20, s[0:1], 0x40                             // 00000000CB08: C0020500 00000040
	s_load_dwordx2 s[16:17], s[0:1], 0x80                      // 00000000CB10: C0060400 00000080
	s_load_dwordx4 s[12:15], s[0:1], 0x58                      // 00000000CB18: C00A0300 00000058
	s_load_dwordx4 s[4:7], s[0:1], 0x70                        // 00000000CB20: C00A0100 00000070
	s_getpc_b64 s[18:19]                                       // 00000000CB28: BE921C00
	s_add_u32 s18, s18, 0xffffa5d8                             // 00000000CB2C: 8012FF12 FFFFA5D8
	s_addc_u32 s19, s19, -1                                    // 00000000CB34: 8213FF13 FFFFFFFF
	s_load_dword s18, s[18:19], 0x0                            // 00000000CB3C: C0020489 00000000
	s_waitcnt lgkmcnt(0)                                       // 00000000CB44: BF8CC07F
	s_add_i32 s33, s8, -1                                      // 00000000CB48: 8121C108
	s_cmp_lt_u32 s33, 64                                       // 00000000CB4C: BF0AC021
	s_mov_b32 s34, 0                                           // 00000000CB50: BEA20080
	s_cbranch_scc1 35                                          // 00000000CB54: BF850023 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xe4>
	s_add_i32 s3, s9, -1                                       // 00000000CB58: 8103C109
	s_cmp_lt_u32 s3, 64                                        // 00000000CB5C: BF0AC003
	s_mov_b32 s19, 0                                           // 00000000CB60: BE930080
	s_cbranch_scc1 112                                         // 00000000CB64: BF850070 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x228>
	s_add_i32 s3, s8, 63                                       // 00000000CB68: 8103BF08
	s_ashr_i32 s19, s3, 31                                     // 00000000CB6C: 90139F03
	s_lshr_b32 s19, s19, 26                                    // 00000000CB70: 8F139A13
	s_add_i32 s3, s3, s19                                      // 00000000CB74: 81031303
	s_ashr_i32 s21, s3, 6                                      // 00000000CB78: 90158603
	s_add_i32 s3, s9, 63                                       // 00000000CB7C: 8103BF09
	s_ashr_i32 s19, s3, 31                                     // 00000000CB80: 90139F03
	s_lshr_b32 s19, s19, 26                                    // 00000000CB84: 8F139A13
	s_add_i32 s3, s3, s19                                      // 00000000CB88: 81031303
	s_ashr_i32 s19, s3, 6                                      // 00000000CB8C: 90138603
	s_mul_i32 s3, s19, s21                                     // 00000000CB90: 92031513
	s_add_i32 s23, s3, 7                                       // 00000000CB94: 81178703
	s_ashr_i32 s22, s23, 31                                    // 00000000CB98: 90169F17
	s_lshr_b32 s22, s22, 29                                    // 00000000CB9C: 8F169D16
	s_add_i32 s23, s23, s22                                    // 00000000CBA0: 81171617
	s_ashr_i32 s22, s23, 3                                     // 00000000CBA4: 90168317
	s_and_b32 s23, s23, -8                                     // 00000000CBA8: 8617C817
	s_sub_i32 s23, s3, s23                                     // 00000000CBAC: 81971703
	s_add_i32 s23, s23, 8                                      // 00000000CBB0: 81178817
	s_ashr_i32 s3, s2, 31                                      // 00000000CBB4: 90039F02
	s_lshr_b32 s3, s3, 29                                      // 00000000CBB8: 8F039D03
	s_add_i32 s26, s2, s3                                      // 00000000CBBC: 811A0302
	s_and_b32 s3, s26, -8                                      // 00000000CBC0: 8603C81A
	s_sub_i32 s25, s2, s3                                      // 00000000CBC4: 81990302
	s_cmp_gt_i32 s25, s23                                      // 00000000CBC8: BF021719
	s_cbranch_scc1 7                                           // 00000000CBCC: BF850007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xec>
	s_mul_i32 s24, s22, s25                                    // 00000000CBD0: 92181916
	s_mov_b64 vcc, exec                                        // 00000000CBD4: BEEA017E
	s_ashr_i32 s2, s26, 3                                      // 00000000CBD8: 9002831A
	s_cbranch_execz 5                                          // 00000000CBDC: BF880005 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xf4>
	s_branch 7                                                 // 00000000CBE0: BF820007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x100>
	s_mov_b32 s3, 0                                            // 00000000CBE4: BE830080
	s_branch 81                                                // 00000000CBE8: BF820051 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x230>
	s_mov_b64 vcc, 0                                           // 00000000CBEC: BEEA0180
	s_ashr_i32 s2, s26, 3                                      // 00000000CBF0: 9002831A
	s_add_i32 s3, s22, -1                                      // 00000000CBF4: 8103C116
	s_mul_i32 s3, s3, s25                                      // 00000000CBF8: 92031903
	s_add_i32 s24, s23, s3                                     // 00000000CBFC: 81180317
	s_abs_i32 s25, s19                                         // 00000000CC00: BE993013
	v_cvt_f32_u32_e32 v1, s25                                  // 00000000CC04: 7E020C19
	v_rcp_iflag_f32_e32 v1, v1                                 // 00000000CC08: 7E024701
	s_add_i32 s22, s24, s2                                     // 00000000CC0C: 81160218
	s_xor_b32 s2, s22, s19                                     // 00000000CC10: 88021316
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 00000000CC14: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 00000000CC1C: 7E020F01
	s_abs_i32 s23, s22                                         // 00000000CC20: BE973016
	s_sub_i32 s24, 0, s25                                      // 00000000CC24: 81981980
	s_ashr_i32 s3, s2, 31                                      // 00000000CC28: 90039F02
	v_readfirstlane_b32 s2, v1                                 // 00000000CC2C: 7E040501
	s_mul_i32 s24, s24, s2                                     // 00000000CC30: 92180218
	s_mul_hi_u32 s24, s2, s24                                  // 00000000CC34: 96181802
	s_add_i32 s2, s2, s24                                      // 00000000CC38: 81021802
	s_mul_hi_u32 s2, s23, s2                                   // 00000000CC3C: 96020217
	s_mul_i32 s24, s2, s25                                     // 00000000CC40: 92181902
	s_add_i32 s26, s2, 1                                       // 00000000CC44: 811A8102
	s_sub_i32 s23, s23, s24                                    // 00000000CC48: 81971817
	s_sub_i32 s24, s23, s25                                    // 00000000CC4C: 81981917
	s_cmp_ge_u32 s23, s25                                      // 00000000CC50: BF091917
	s_cselect_b32 s2, s26, s2                                  // 00000000CC54: 8502021A
	s_cselect_b32 s24, s24, s23                                // 00000000CC58: 85181718
	s_add_i32 s23, s2, 1                                       // 00000000CC5C: 81178102
	s_cmp_ge_u32 s24, s25                                      // 00000000CC60: BF091918
	s_cselect_b32 s23, s23, s2                                 // 00000000CC64: 85170217
	s_lshr_b32 s2, s21, 30                                     // 00000000CC68: 8F029E15
	s_xor_b32 s23, s23, s3                                     // 00000000CC6C: 88170317
	s_add_i32 s2, s21, s2                                      // 00000000CC70: 81020215
	s_sub_i32 s3, s23, s3                                      // 00000000CC74: 81830317
	s_mul_i32 s23, s3, s19                                     // 00000000CC78: 92171303
	s_sub_i32 s23, s22, s23                                    // 00000000CC7C: 81971716
	s_and_b32 s22, s2, -4                                      // 00000000CC80: 8616C402
	s_sub_i32 s2, s21, s22                                     // 00000000CC84: 81821615
	s_cmp_ge_i32 s3, s22                                       // 00000000CC88: BF031603
	s_cselect_b32 s22, s2, 4                                   // 00000000CC8C: 85168402
	s_ashr_i32 s2, s3, 31                                      // 00000000CC90: 90029F03
	s_lshr_b32 s2, s2, 30                                      // 00000000CC94: 8F029E02
	s_abs_i32 s25, s22                                         // 00000000CC98: BE993016
	v_cvt_f32_u32_e32 v1, s25                                  // 00000000CC9C: 7E020C19
	s_add_i32 s2, s3, s2                                       // 00000000CCA0: 81020203
	s_and_b32 s2, s2, -4                                       // 00000000CCA4: 8602C402
	s_sub_i32 s2, s3, s2                                       // 00000000CCA8: 81820203
	v_rcp_iflag_f32_e32 v1, v1                                 // 00000000CCAC: 7E024701
	s_mul_i32 s21, s2, s19                                     // 00000000CCB0: 92151302
	s_add_i32 s21, s21, s23                                    // 00000000CCB4: 81151715
	s_xor_b32 s19, s21, s22                                    // 00000000CCB8: 88131615
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 00000000CCBC: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 00000000CCC4: 7E020F01
	s_ashr_i32 s19, s19, 31                                    // 00000000CCC8: 90139F13
	s_abs_i32 s24, s21                                         // 00000000CCCC: BE983015
	s_sub_i32 s26, 0, s25                                      // 00000000CCD0: 819A1980
	v_readfirstlane_b32 s23, v1                                // 00000000CCD4: 7E2E0501
	s_mul_i32 s26, s26, s23                                    // 00000000CCD8: 921A171A
	s_mul_hi_u32 s26, s23, s26                                 // 00000000CCDC: 961A1A17
	s_add_i32 s23, s23, s26                                    // 00000000CCE0: 81171A17
	s_mul_hi_u32 s23, s24, s23                                 // 00000000CCE4: 96171718
	s_mul_i32 s26, s23, s25                                    // 00000000CCE8: 921A1917
	s_sub_i32 s24, s24, s26                                    // 00000000CCEC: 81981A18
	s_add_i32 s27, s23, 1                                      // 00000000CCF0: 811B8117
	s_sub_i32 s26, s24, s25                                    // 00000000CCF4: 819A1918
	s_cmp_ge_u32 s24, s25                                      // 00000000CCF8: BF091918
	s_cselect_b32 s23, s27, s23                                // 00000000CCFC: 8517171B
	s_cselect_b32 s26, s26, s24                                // 00000000CD00: 851A181A
	s_add_i32 s24, s23, 1                                      // 00000000CD04: 81188117
	s_cmp_ge_u32 s26, s25                                      // 00000000CD08: BF09191A
	s_cselect_b32 s23, s24, s23                                // 00000000CD0C: 85171718
	s_xor_b32 s23, s23, s19                                    // 00000000CD10: 88171317
	s_sub_i32 s19, s23, s19                                    // 00000000CD14: 81931317
	s_mul_i32 s22, s19, s22                                    // 00000000CD18: 92161613
	s_sub_i32 s21, s21, s22                                    // 00000000CD1C: 81951615
	s_add_i32 s3, s21, s3                                      // 00000000CD20: 81030315
	s_sub_i32 s2, s3, s2                                       // 00000000CD24: 81820203
	s_mov_b32 s3, s2                                           // 00000000CD28: BE830002
	s_mov_b32 s2, s19                                          // 00000000CD2C: BE820013
	s_add_i32 s19, s9, 15                                      // 00000000CD30: 81138F09
	s_add_i32 s21, s10, 63                                     // 00000000CD34: 8115BF0A
	s_ashr_i32 s22, s21, 31                                    // 00000000CD38: 90169F15
	s_lshr_b32 s22, s22, 26                                    // 00000000CD3C: 8F169A16
	s_add_i32 s21, s21, s22                                    // 00000000CD40: 81151615
	s_ashr_i32 s21, s21, 6                                     // 00000000CD44: 90158615
	s_ashr_i32 s22, s19, 31                                    // 00000000CD48: 90169F13
	s_lshr_b32 s22, s22, 26                                    // 00000000CD4C: 8F169A16
	s_add_i32 s19, s19, s22                                    // 00000000CD50: 81131613
	s_ashr_i32 s19, s19, 6                                     // 00000000CD54: 90138613
	s_lshl_b32 s25, s21, 12                                    // 00000000CD58: 8E198C15
	s_lshl_b32 s26, s21, 10                                    // 00000000CD5C: 8E1A8A15
	s_add_i32 s19, s19, -1                                     // 00000000CD60: 8113C113
	s_mul_i32 s19, s25, s19                                    // 00000000CD64: 92131319
	s_add_i32 s18, s18, -1                                     // 00000000CD68: 8112C112
	s_mul_i32 s18, s18, s26                                    // 00000000CD6C: 92121A12
	s_add_i32 s19, s26, s19                                    // 00000000CD70: 8113131A
	s_add_i32 s22, s19, s18                                    // 00000000CD74: 81161213
	s_add_i32 s18, s10, 0x7f                                   // 00000000CD78: 8112FF0A 0000007F
	s_ashr_i32 s19, s18, 31                                    // 00000000CD80: 90139F12
	s_lshr_b32 s19, s19, 25                                    // 00000000CD84: 8F139913
	s_add_i32 s18, s18, s19                                    // 00000000CD88: 81121312
	s_ashr_i32 s23, s18, 7                                     // 00000000CD8C: 90178712
	s_add_i32 s18, s23, -1                                     // 00000000CD90: 8112C117
	s_mul_i32 s19, s18, s8                                     // 00000000CD94: 92130812
	s_add_i32 s19, s33, s19                                    // 00000000CD98: 81131321
	s_lshl_b32 s19, s19, 2                                     // 00000000CD9C: 8E138213
	s_add_i32 s24, s9, 0x7f                                    // 00000000CDA0: 8118FF09 0000007F
	s_ashr_i32 s27, s24, 31                                    // 00000000CDA8: 901B9F18
	s_lshr_b32 s27, s27, 25                                    // 00000000CDAC: 8F1B991B
	s_add_i32 s24, s24, s27                                    // 00000000CDB0: 81181B18
	s_ashr_i32 s24, s24, 7                                     // 00000000CDB4: 90188718
	s_add_i32 s24, s24, -1                                     // 00000000CDB8: 8118C118
	s_mul_i32 s24, s24, s23                                    // 00000000CDBC: 92181718
	s_add_i32 s18, s18, s24                                    // 00000000CDC0: 81121812
	s_lshl_b32 s18, s18, 2                                     // 00000000CDC4: 8E128212
	s_lshl_b32 s24, s3, 6                                      // 00000000CDC8: 8E188603
	v_and_b32_e32 v72, 7, v0                                   // 00000000CDCC: 26900087
	v_lshrrev_b32_e32 v1, 2, v0                                // 00000000CDD0: 20020082
	v_and_b32_e32 v34, 62, v1                                  // 00000000CDD4: 264402BE
	v_add_u32_e32 v2, s24, v34                                 // 00000000CDD8: 68044418
	v_lshlrev_b32_e32 v73, 4, v72                              // 00000000CDDC: 24929084
	v_mul_lo_u32 v74, v2, s11                                  // 00000000CDE0: D285004A 00001702
	v_add_u32_e32 v41, v74, v73                                // 00000000CDE8: 6852934A
	v_lshrrev_b32_e32 v17, 6, v0                               // 00000000CDEC: 20220086
	v_lshlrev_b32_e32 v2, 4, v0                                // 00000000CDF0: 24040084
	v_and_b32_e32 v16, 0x3f0, v2                               // 00000000CDF4: 262004FF 000003F0
	s_mul_i32 s25, s2, s25                                     // 00000000CDFC: 92191902
	v_mul_lo_u32 v2, s26, v17                                  // 00000000CE00: D2850002 0002221A
	v_or_b32_e32 v2, v2, v16                                   // 00000000CE08: 28042102
	v_add_u32_e32 v10, s25, v2                                 // 00000000CE0C: 68140419
	v_and_b32_e32 v11, 15, v0                                  // 00000000CE10: 2616008F
	v_or_b32_e32 v39, s24, v11                                 // 00000000CE14: 284E1618
	s_lshr_b32 s24, s2, 31                                     // 00000000CE18: 8F189F02
	s_add_i32 s24, s2, s24                                     // 00000000CE1C: 81181802
	s_lshr_b32 s24, s24, 1                                     // 00000000CE20: 8F188118
	s_mul_i32 s23, s24, s23                                    // 00000000CE24: 92171718
	s_mul_i32 s24, s11, s33                                    // 00000000CE28: 9218210B
	s_add_i32 s26, s24, s10                                    // 00000000CE2C: 811A0A18
	s_and_b32 s25, s13, 0xffff                                 // 00000000CE30: 8619FF0D 0000FFFF
	s_mov_b32 s27, 0x20000                                     // 00000000CE38: BE9B00FF 00020000
	s_mov_b32 s24, s12                                         // 00000000CE40: BE98000C
	v_add_u32_e32 v26, s11, v41                                // 00000000CE44: 6834520B
	buffer_load_dwordx4 v[6:9], v41, s[24:27], 0 offen         // 00000000CE48: E05C1000 80060629
	buffer_load_dwordx4 v[2:5], v26, s[24:27], 0 offen         // 00000000CE50: E05C1000 8006021A
	s_and_b32 s29, s15, 0xffff                                 // 00000000CE58: 861DFF0F 0000FFFF
	s_mov_b32 s28, s14                                         // 00000000CE60: BE9C000E
	s_mov_b32 s30, s22                                         // 00000000CE64: BE9E0016
	s_mov_b32 s31, s27                                         // 00000000CE68: BE9F001B
	buffer_load_dwordx4 v[22:25], v10, s[28:31], 0 offen       // 00000000CE6C: E05C1000 8007160A
	buffer_load_dwordx4 v[18:21], v10, s[28:31], 0 offen offset:1024// 00000000CE74: E05C1400 8007120A
	s_add_i32 s30, s19, 4                                      // 00000000CE7C: 811E8413
	s_and_b32 s37, s7, 0xffff                                  // 00000000CE80: 8625FF07 0000FFFF
	s_mov_b32 s36, s6                                          // 00000000CE88: BEA40006
	s_mov_b32 s38, s30                                         // 00000000CE8C: BEA6001E
	s_mov_b32 s39, s27                                         // 00000000CE90: BEA7001B
	v_lshlrev_b32_e32 v10, 2, v39                              // 00000000CE94: 24144E82
	buffer_load_dword v15, v10, s[36:39], 0 offen              // 00000000CE98: E0501000 80090F0A
	buffer_load_dword v14, v10, s[36:39], 0 offen offset:64    // 00000000CEA0: E0501040 80090E0A
	buffer_load_dword v12, v10, s[36:39], 0 offen offset:128   // 00000000CEA8: E0501080 80090C0A
	buffer_load_dword v13, v10, s[36:39], 0 offen offset:192   // 00000000CEB0: E05010C0 80090D0A
	s_add_i32 s40, s18, 4                                      // 00000000CEB8: 81288412
	s_and_b32 s17, s17, 0xffff                                 // 00000000CEBC: 8611FF11 0000FFFF
	s_mov_b32 s18, s40                                         // 00000000CEC4: BE920028
	s_mov_b32 s19, s27                                         // 00000000CEC8: BE93001B
	s_lshl_b32 s15, s23, 2                                     // 00000000CECC: 8E0F8217
	v_mov_b32_e32 v40, s15                                     // 00000000CED0: 7E50020F
	buffer_load_dword v10, v40, s[16:19], 0 offen              // 00000000CED4: E0501000 80040A28
	s_load_dword s10, s[0:1], 0x28                             // 00000000CEDC: C0020280 00000028
	v_and_b32_e32 v38, 6, v1                                   // 00000000CEE4: 264C0286
	v_xor_b32_e32 v80, v38, v72                                // 00000000CEE8: 2AA09126
	v_lshlrev_b32_e32 v27, 7, v34                              // 00000000CEEC: 24364487
	v_lshl_or_b32 v37, v80, 4, v27                             // 00000000CEF0: D2000025 046D0950
	v_lshlrev_b32_e32 v27, 7, v11                              // 00000000CEF8: 24361687
	v_bfe_u32 v36, v0, 4, 2                                    // 00000000CEFC: D1C80024 02090900
	v_xor_b32_e32 v35, v36, v72                                // 00000000CF04: 2A469124
	v_lshl_or_b32 v70, v35, 4, v27                             // 00000000CF08: D2000046 046D0923
	s_ashr_i32 s0, s20, 31                                     // 00000000CF10: 90009F14
	s_lshr_b32 s0, s0, 29                                      // 00000000CF14: 8F009D00
	s_add_i32 s20, s20, s0                                     // 00000000CF18: 81140014
	s_ashr_i32 s7, s20, 3                                      // 00000000CF1C: 90078314
	s_mov_b32 s23, s27                                         // 00000000CF20: BE97001B
	s_mov_b32 s0, s29                                          // 00000000CF24: BE80001D
	s_mov_b32 s29, s37                                         // 00000000CF28: BE9D0025
	v_add_u32_e32 v42, 0x80, v26                               // 00000000CF2C: 685434FF 00000080
	buffer_load_dwordx4 v[30:33], v41, s[24:27], 0 offen offset:128// 00000000CF34: E05C1080 80061E29
	buffer_load_dwordx4 v[26:29], v42, s[24:27], 0 offen       // 00000000CF3C: E05C1000 80061A2A
	v_add_lshl_u32 v39, v39, s8, 2                             // 00000000CF44: D1FE0027 02081127
	buffer_load_dword v79, v39, s[36:39], 0 offen              // 00000000CF4C: E0501000 80094F27
	buffer_load_dword v78, v39, s[36:39], 0 offen offset:64    // 00000000CF54: E0501040 80094E27
	buffer_load_dword v76, v39, s[36:39], 0 offen offset:128   // 00000000CF5C: E0501080 80094C27
	buffer_load_dword v75, v39, s[36:39], 0 offen offset:192   // 00000000CF64: E05010C0 80094B27
	buffer_load_dword v77, v40, s[16:19], 0 offen offset:4     // 00000000CF6C: E0501004 80044D28
	s_waitcnt vmcnt(7)                                         // 00000000CF74: BF8C0F77
	v_pk_mul_f32 v[68:69], v[10:11], v[14:15] op_sel_hi:[0,1]  // 00000000CF78: D3B14044 10021D0A
	v_pk_mul_f32 v[66:67], v[10:11], v[12:13] op_sel_hi:[0,1]  // 00000000CF80: D3B14042 1002190A
	ds_write_b128 v37, v[6:9]                                  // 00000000CF88: D9BE0000 00000625
	v_or_b32_e32 v6, 1, v38                                    // 00000000CF90: 280C4C81
	v_xor_b32_e32 v7, v6, v72                                  // 00000000CF94: 2A0E9106
	v_sub_u32_e32 v6, v7, v80                                  // 00000000CF98: 6A0CA107
	v_lshl_add_u32 v6, v6, 4, v37                              // 00000000CF9C: D1FD0006 04950906
	v_sub_u32_e32 v7, v80, v7                                  // 00000000CFA4: 6A0E0F50
	v_lshl_add_u32 v90, v7, 4, v6                              // 00000000CFA8: D1FD005A 04190907
	ds_write_b128 v6, v[2:5] offset:128                        // 00000000CFB0: D9BE0080 00000206
	s_movk_i32 s1, 0x80                                        // 00000000CFB8: B0010080
	s_waitcnt lgkmcnt(0)                                       // 00000000CFBC: BF8CC07F
	s_barrier                                                  // 00000000CFC0: BF8A0000
	v_or_b32_e32 v2, 4, v36                                    // 00000000CFC4: 28044884
	v_xor_b32_e32 v2, v2, v72                                  // 00000000CFC8: 2A049102
	v_sub_u32_e32 v2, v2, v35                                  // 00000000CFCC: 6A044702
	v_lshlrev_b32_e32 v2, 4, v2                                // 00000000CFD0: 24040484
	v_add_u32_e32 v71, v70, v2                                 // 00000000CFD4: 688E0546
	s_add_i32 s7, s7, -2                                       // 00000000CFD8: 8107C207
	v_or_b32_e32 v82, 1, v1                                    // 00000000CFDC: 28A40281
	v_sub_u32_e32 v2, v82, v34                                 // 00000000CFE0: 6A044552
	v_lshlrev_b32_e32 v83, 7, v2                               // 00000000CFE4: 24A60487
	v_lshlrev_b32_e32 v3, 10, v17                              // 00000000CFE8: 2406228A
	v_lshl_or_b32 v3, s2, 12, v3                               // 00000000CFEC: D2000003 040D1802
	v_mul_lo_u32 v3, s21, v3                                   // 00000000CFF4: D2850003 00020615
	v_or_b32_e32 v3, v3, v16                                   // 00000000CFFC: 28062103
	v_add_u32_e32 v81, 0xfffff800, v3                          // 00000000D000: 68A206FF FFFFF800
	v_add_u32_e32 v84, -1, v2                                  // 00000000D008: 68A804C1
	v_lshlrev_b32_e32 v85, 2, v11                              // 00000000D00C: 24AA1682
	s_lshl_b32 s18, s3, 8                                      // 00000000D010: 8E128803
	s_mul_i32 s13, s8, 12                                      // 00000000D014: 920D8C08
	s_add_i32 s13, s18, s13                                    // 00000000D018: 810D0D12
	v_mov_b32_e32 v86, s13                                     // 00000000D01C: 7EAC020D
	s_lshl_b32 s13, s8, 3                                      // 00000000D020: 8E0D8308
	s_add_i32 s18, s18, s13                                    // 00000000D024: 81120D12
	v_mov_b32_e32 v87, s18                                     // 00000000D028: 7EAE0212
	s_add_i32 s15, s15, 12                                     // 00000000D02C: 810F8C0F
	v_add_u32_e32 v88, s11, v74                                // 00000000D030: 68B0940B
	v_mov_b32_e32 v5, 0                                        // 00000000D034: 7E0A0280
	v_mov_b32_e32 v89, 0xffffff80                              // 00000000D038: 7EB202FF FFFFFF80
	s_mov_b32 s20, s14                                         // 00000000D040: BE94000E
	s_mov_b32 s21, s0                                          // 00000000D044: BE950000
	s_mov_b32 s28, s6                                          // 00000000D048: BE9C0006
	s_mov_b32 s18, s40                                         // 00000000D04C: BE920028
	v_mov_b32_e32 v4, 0                                        // 00000000D050: 7E080280
	v_mov_b32_e32 v3, 0                                        // 00000000D054: 7E060280
	v_mov_b32_e32 v2, 0                                        // 00000000D058: 7E040280
	v_mov_b32_e32 v9, 0                                        // 00000000D05C: 7E120280
	v_mov_b32_e32 v8, 0                                        // 00000000D060: 7E100280
	v_mov_b32_e32 v7, 0                                        // 00000000D064: 7E0E0280
	v_mov_b32_e32 v6, 0                                        // 00000000D068: 7E0C0280
	v_mov_b32_e32 v13, 0                                       // 00000000D06C: 7E1A0280
	v_mov_b32_e32 v12, 0                                       // 00000000D070: 7E180280
	v_mov_b32_e32 v11, 0                                       // 00000000D074: 7E160280
	v_mov_b32_e32 v10, 0                                       // 00000000D078: 7E140280
	ds_read_b128 v[62:65], v70                                 // 00000000D07C: D9FE0000 3E000046
	ds_read_b128 v[58:61], v70 offset:2048                     // 00000000D084: D9FE0800 3A000046
	ds_read_b128 v[54:57], v71                                 // 00000000D08C: D9FE0000 36000047
	ds_read_b128 v[46:49], v71 offset:2048                     // 00000000D094: D9FE0800 2E000047
	ds_read_b128 v[50:53], v70 offset:4096                     // 00000000D09C: D9FE1000 32000046
	ds_read_b128 v[42:45], v70 offset:6144                     // 00000000D0A4: D9FE1800 2A000046
	ds_read_b128 v[38:41], v71 offset:4096                     // 00000000D0AC: D9FE1000 26000047
	ds_read_b128 v[34:37], v71 offset:6144                     // 00000000D0B4: D9FE1800 22000047
	v_mov_b32_e32 v17, 0                                       // 00000000D0BC: 7E220280
	v_mov_b32_e32 v16, 0                                       // 00000000D0C0: 7E200280
	v_mov_b32_e32 v15, 0                                       // 00000000D0C4: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 00000000D0C8: 7E1C0280
	s_waitcnt vmcnt(8) lgkmcnt(7)                              // 00000000D0CC: BF8C0778
	v_mfma_f32_16x16x32_fp8_fp8 v[104:107], v[22:23], v[62:63], 0// 00000000D0D0: D3F30068 02027D16
	s_waitcnt lgkmcnt(5)                                       // 00000000D0D8: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[100:103], v[22:23], v[58:59], 0// 00000000D0DC: D3F30064 02027516
	s_waitcnt lgkmcnt(3)                                       // 00000000D0E4: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[22:23], v[50:51], 0// 00000000D0E8: D3F3005C 02026516
	s_waitcnt lgkmcnt(1)                                       // 00000000D0F0: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[96:99], v[22:23], v[42:43], 0// 00000000D0F4: D3F30060 02025516
	v_add_u32_e32 v81, 0x1000, v81                             // 00000000D0FC: 68A2A2FF 00001000
	v_mfma_f32_16x16x32_fp8_fp8 v[110:113], v[24:25], v[64:65], v[104:107]// 00000000D104: D3F3006E 05A28118
	v_add_u32_e32 v117, v73, v74                               // 00000000D10C: 68EA9549
	v_add_u32_e32 v116, v73, v88                               // 00000000D110: 68E8B149
	buffer_load_dwordx4 v[62:65], v81, s[20:23], 0 offen       // 00000000D114: E05C1000 80053E51
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[24:25], v[60:61], v[100:103]// 00000000D11C: D3F30066 05927918
	buffer_load_dwordx4 v[58:61], v81, s[20:23], 0 offen offset:1024// 00000000D124: E05C1400 80053A51
	s_waitcnt lgkmcnt(0)                                       // 00000000D12C: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[92:95], v[24:25], v[52:53], v[92:95]// 00000000D130: D3F3005C 05726918
	s_barrier                                                  // 00000000D138: BF8A0000
	buffer_load_dwordx4 v[106:109], v117, s[24:27], 0 offen offset:256// 00000000D13C: E05C1100 80066A75
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[24:25], v[44:45], v[96:99]// 00000000D144: D3F30032 05825918
	s_nop 2                                                    // 00000000D14C: BF800002
	buffer_load_dwordx4 v[98:101], v116, s[24:27], 0 offen offset:256// 00000000D150: E05C1100 80066274
	s_waitcnt vmcnt(11)                                        // 00000000D158: BF8C0F7B
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[18:19], v[54:55], v[110:113]// 00000000D15C: D3F3002A 05BA6D12
	v_ashrrev_i32_e32 v22, 31, v82                             // 00000000D164: 222CA49F
	v_add_u32_e32 v54, -1, v82                                 // 00000000D168: 686CA4C1
	s_waitcnt vmcnt(10)                                        // 00000000D16C: BF8C0F7A
	ds_write_b128 v90, v[30:33]                                // 00000000D170: D9BE0000 00001E5A
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[18:19], v[46:47], v[102:105]// 00000000D178: D3F3001E 059A5D12
	v_lshrrev_b32_e32 v22, 29, v22                             // 00000000D180: 202C2C9D
	v_ashrrev_i32_e32 v47, 31, v54                             // 00000000D184: 225E6C9F
	v_add_u32_e32 v46, v82, v22                                // 00000000D188: 685C2D52
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[18:19], v[38:39], v[92:95]// 00000000D18C: D3F30016 05724D12
	v_lshrrev_b32_e32 v38, 29, v47                             // 00000000D194: 204C5E9D
	v_and_b32_e32 v39, -8, v46                                 // 00000000D198: 264E5CC8
	v_add_u32_e32 v38, v54, v38                                // 00000000D19C: 684C4D36
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[18:19], v[34:35], v[50:53]// 00000000D1A0: D3F30032 04CA4512
	v_sub_u32_e32 v19, v82, v39                                // 00000000D1A8: 6A264F52
	v_and_b32_e32 v18, -8, v38                                 // 00000000D1AC: 26244CC8
	v_xor_b32_e32 v92, v19, v72                                // 00000000D1B0: 2AB89113
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[20:21], v[56:57], v[42:45]// 00000000D1B4: D3F3002A 04AA7114
	v_sub_u32_e32 v19, v54, v18                                // 00000000D1BC: 6A262536
	v_sub_u32_e32 v18, v92, v80                                // 00000000D1C0: 6A24A15C
	v_xor_b32_e32 v80, v19, v72                                // 00000000D1C4: 2AA09113
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[20:21], v[48:49], v[30:33]// 00000000D1C8: D3F3001E 047A6114
	v_lshlrev_b32_e32 v18, 4, v18                              // 00000000D1D0: 24242484
	v_sub_u32_e32 v19, v80, v92                                // 00000000D1D4: 6A26B950
	v_add3_u32 v18, v90, v83, v18                              // 00000000D1D8: D1FF0012 044AA75A
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[20:21], v[40:41], v[22:25]// 00000000D1E0: D3F30016 045A5114
	v_lshl_add_u32 v91, v19, 4, v89                            // 00000000D1E8: D1FD005B 05650913
	s_waitcnt vmcnt(9)                                         // 00000000D1F0: BF8C0F79
	ds_write_b128 v18, v[26:29]                                // 00000000D1F4: D9BE0000 00001A12
	v_add_u32_e32 v56, v18, v91                                // 00000000D1FC: 6870B712
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[20:21], v[36:37], v[50:53]// 00000000D200: D3F30012 04CA4914
	v_fmac_f32_e32 v14, v42, v69                               // 00000000D208: 761C8B2A
	v_fmac_f32_e32 v15, v43, v69                               // 00000000D20C: 761E8B2B
	v_fmac_f32_e32 v16, v44, v69                               // 00000000D210: 76208B2C
	v_fmac_f32_e32 v17, v45, v69                               // 00000000D214: 76228B2D
	v_fmac_f32_e32 v10, v30, v68                               // 00000000D218: 7614891E
	v_fmac_f32_e32 v11, v31, v68                               // 00000000D21C: 7616891F
	v_fmac_f32_e32 v12, v32, v68                               // 00000000D220: 76188920
	v_fmac_f32_e32 v13, v33, v68                               // 00000000D224: 761A8921
	v_fmac_f32_e32 v6, v22, v66                                // 00000000D228: 760C8516
	v_fmac_f32_e32 v7, v23, v66                                // 00000000D22C: 760E8517
	v_fmac_f32_e32 v8, v24, v66                                // 00000000D230: 76108518
	v_fmac_f32_e32 v9, v25, v66                                // 00000000D234: 76128519
	v_fmac_f32_e32 v2, v18, v67                                // 00000000D238: 76048712
	v_fmac_f32_e32 v3, v19, v67                                // 00000000D23C: 76068713
	v_fmac_f32_e32 v4, v20, v67                                // 00000000D240: 76088714
	v_fmac_f32_e32 v5, v21, v67                                // 00000000D244: 760A8715
	s_waitcnt lgkmcnt(0)                                       // 00000000D248: BF8CC07F
	s_barrier                                                  // 00000000D24C: BF8A0000
	ds_read_b128 v[18:21], v70                                 // 00000000D250: D9FE0000 12000046
	ds_read_b128 v[24:27], v71                                 // 00000000D258: D9FE0000 18000047
	ds_read_b128 v[66:69], v70 offset:2048                     // 00000000D260: D9FE0800 42000046
	ds_read_b128 v[48:51], v71 offset:2048                     // 00000000D268: D9FE0800 30000047
	ds_read_b128 v[52:55], v70 offset:4096                     // 00000000D270: D9FE1000 34000046
	ds_read_b128 v[38:41], v71 offset:4096                     // 00000000D278: D9FE1000 26000047
	ds_read_b128 v[44:47], v70 offset:6144                     // 00000000D280: D9FE1800 2C000046
	ds_read_b128 v[34:37], v71 offset:6144                     // 00000000D288: D9FE1800 22000047
	v_add_u32_e32 v22, v85, v87                                // 00000000D290: 682CAF55
	s_waitcnt vmcnt(3) lgkmcnt(7)                              // 00000000D294: BF8C0773
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[62:63], v[18:19], 0// 00000000D298: D3F3001C 0202253E
	buffer_load_dword v115, v22, s[28:31], 0 offen             // 00000000D2A0: E0501000 80077316
	buffer_load_dword v114, v22, s[28:31], 0 offen offset:64   // 00000000D2A8: E0501040 80077216
	buffer_load_dword v112, v22, s[28:31], 0 offen offset:128  // 00000000D2B0: E0501080 80077016
	buffer_load_dword v113, v22, s[28:31], 0 offen offset:192  // 00000000D2B8: E05010C0 80077116
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[64:65], v[20:21], v[28:31]// 00000000D2C0: D3F30012 04722940
	s_add_i32 s6, s15, -4                                      // 00000000D2C8: 8106C40F
	v_mov_b32_e32 v22, s6                                      // 00000000D2CC: 7E2C0206
	buffer_load_dword v110, v22, s[16:19], 0 offen             // 00000000D2D0: E0501000 80046E16
	s_waitcnt vmcnt(7) lgkmcnt(6)                              // 00000000D2D8: BF8C0677
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[58:59], v[24:25], v[18:21]// 00000000D2DC: D3F3001C 044A313A
	buffer_load_dwordx4 v[22:25], v81, s[20:23], 0 offen offset:2048// 00000000D2E4: E05C1800 80051651
	s_nop 1                                                    // 00000000D2EC: BF800001
	buffer_load_dwordx4 v[18:21], v81, s[20:23], 0 offen offset:3072// 00000000D2F0: E05C1C00 80051251
	s_waitcnt lgkmcnt(0)                                       // 00000000D2F8: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[94:97], v[60:61], v[26:27], v[28:31]// 00000000D2FC: D3F3005E 0472353C
	s_barrier                                                  // 00000000D304: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[102:105], v[62:63], v[66:67], 0// 00000000D308: D3F30066 0202853E
	s_nop 0                                                    // 00000000D310: BF800000
	buffer_load_dwordx4 v[30:33], v117, s[24:27], 0 offen offset:384// 00000000D314: E05C1180 80061E75
	buffer_load_dwordx4 v[26:29], v116, s[24:27], 0 offen offset:384// 00000000D31C: E05C1180 80061A74
	s_waitcnt vmcnt(10)                                        // 00000000D324: BF8C0F7A
	ds_write_b128 v56, v[106:109]                              // 00000000D328: D9BE0000 00006A38
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[64:65], v[68:69], v[102:105]// 00000000D330: D3F30042 059A8940
	v_sub_u32_e32 v42, v92, v80                                // 00000000D338: 6A54A15C
	v_lshlrev_b32_e32 v92, 4, v42                              // 00000000D33C: 24B85484
	v_add3_u32 v93, v92, s1, v56                               // 00000000D340: D1FF005D 04E0035C
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[58:59], v[48:49], v[66:69]// 00000000D348: D3F30042 050A613A
	s_waitcnt vmcnt(9)                                         // 00000000D350: BF8C0F79
	ds_write_b128 v93, v[98:101]                               // 00000000D354: D9BE0000 0000625D
	v_mul_f32_e32 v42, v79, v77                                // 00000000D35C: 0A549B4F
	v_mul_f32_e32 v78, v78, v77                                // 00000000D360: 0A9C9B4E
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[60:61], v[50:51], v[66:69]// 00000000D364: D3F30030 050A653C
	v_mul_f32_e32 v57, v76, v77                                // 00000000D36C: 0A729B4C
	v_mul_f32_e32 v56, v75, v77                                // 00000000D370: 0A709B4B
	v_fmac_f32_e32 v14, v94, v42                               // 00000000D374: 761C555E
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[62:63], v[52:53], 0// 00000000D378: D3F30042 0202693E
	v_fmac_f32_e32 v15, v95, v42                               // 00000000D380: 761E555F
	v_fmac_f32_e32 v16, v96, v42                               // 00000000D384: 76205560
	v_fmac_f32_e32 v17, v97, v42                               // 00000000D388: 76225561
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[64:65], v[54:55], v[66:69]// 00000000D38C: D3F30034 050A6D40
	v_fmac_f32_e32 v10, v48, v78                               // 00000000D394: 76149D30
	v_fmac_f32_e32 v11, v49, v78                               // 00000000D398: 76169D31
	v_add_u32_e32 v90, v93, v91                                // 00000000D39C: 68B4B75D
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[58:59], v[38:39], v[52:55]// 00000000D3A0: D3F30034 04D24D3A
	v_mfma_f32_16x16x32_fp8_fp8 v[40:43], v[60:61], v[40:41], v[52:55]// 00000000D3A8: D3F30028 04D2513C
	v_fmac_f32_e32 v12, v50, v78                               // 00000000D3B0: 76189D32
	v_fmac_f32_e32 v13, v51, v78                               // 00000000D3B4: 761A9D33
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[62:63], v[44:45], 0// 00000000D3B8: D3F30030 0202593E
	s_nop 3                                                    // 00000000D3C0: BF800003
	v_fmac_f32_e32 v6, v40, v57                                // 00000000D3C4: 760C7328
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[64:65], v[46:47], v[48:51]// 00000000D3C8: D3F3002C 04C25D40
	v_fmac_f32_e32 v7, v41, v57                                // 00000000D3D0: 760E7329
	v_fmac_f32_e32 v8, v42, v57                                // 00000000D3D4: 7610732A
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[58:59], v[34:35], v[44:47]// 00000000D3D8: D3F30026 04B2453A
	v_fmac_f32_e32 v9, v43, v57                                // 00000000D3E0: 7612732B
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[60:61], v[36:37], v[38:41]// 00000000D3E4: D3F30022 049A493C
	s_nop 6                                                    // 00000000D3EC: BF800006
	v_fmac_f32_e32 v2, v34, v56                                // 00000000D3F0: 76047122
	v_fmac_f32_e32 v3, v35, v56                                // 00000000D3F4: 76067123
	v_fmac_f32_e32 v4, v36, v56                                // 00000000D3F8: 76087124
	v_fmac_f32_e32 v5, v37, v56                                // 00000000D3FC: 760A7125
	s_waitcnt lgkmcnt(0)                                       // 00000000D400: BF8CC07F
	s_barrier                                                  // 00000000D404: BF8A0000
	ds_read_b128 v[62:65], v70                                 // 00000000D408: D9FE0000 3E000046
	ds_read_b128 v[54:57], v71                                 // 00000000D410: D9FE0000 36000047
	ds_read_b128 v[58:61], v70 offset:2048                     // 00000000D418: D9FE0800 3A000046
	ds_read_b128 v[46:49], v71 offset:2048                     // 00000000D420: D9FE0800 2E000047
	ds_read_b128 v[50:53], v70 offset:4096                     // 00000000D428: D9FE1000 32000046
	ds_read_b128 v[38:41], v71 offset:4096                     // 00000000D430: D9FE1000 26000047
	ds_read_b128 v[42:45], v70 offset:6144                     // 00000000D438: D9FE1800 2A000046
	ds_read_b128 v[34:37], v71 offset:6144                     // 00000000D440: D9FE1800 22000047
	v_add_u32_e32 v66, v85, v86                                // 00000000D448: 6884AD55
	v_mov_b32_e32 v67, s15                                     // 00000000D44C: 7E86020F
	buffer_load_dword v79, v66, s[28:31], 0 offen              // 00000000D450: E0501000 80074F42
	buffer_load_dword v78, v66, s[28:31], 0 offen offset:64    // 00000000D458: E0501040 80074E42
	buffer_load_dword v76, v66, s[28:31], 0 offen offset:128   // 00000000D460: E0501080 80074C42
	buffer_load_dword v75, v66, s[28:31], 0 offen offset:192   // 00000000D468: E05010C0 80074B42
	buffer_load_dword v77, v67, s[16:19], 0 offen              // 00000000D470: E0501000 80044D43
	s_waitcnt vmcnt(9)                                         // 00000000D478: BF8C0F79
	v_pk_mul_f32 v[68:69], v[110:111], v[114:115] op_sel_hi:[0,1]// 00000000D47C: D3B14044 1002E56E
	v_pk_mul_f32 v[66:67], v[110:111], v[112:113] op_sel_hi:[0,1]// 00000000D484: D3B14042 1002E16E
	s_add_i32 s34, s34, 2                                      // 00000000D48C: 81228222
	v_add_u32_e32 v82, v82, v84                                // 00000000D490: 68A4A952
	v_add_u32_e32 v86, s13, v86                                // 00000000D494: 68ACAC0D
	v_add_u32_e32 v87, s13, v87                                // 00000000D498: 68AEAE0D
	s_add_i32 s15, s15, 8                                      // 00000000D49C: 810F880F
	v_add_u32_e32 v88, 0x100, v88                              // 00000000D4A0: 68B0B0FF 00000100
	s_cmp_lt_i32 s34, s7                                       // 00000000D4A8: BF040722
	v_add_u32_e32 v74, 0x100, v74                              // 00000000D4AC: 689494FF 00000100
	s_cbranch_scc1 65285                                       // 00000000D4B4: BF85FF05 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE0ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x5cc>
	s_waitcnt vmcnt(8) lgkmcnt(7)                              // 00000000D4B8: BF8C0778
	v_mfma_f32_16x16x32_fp8_fp8 v[82:85], v[22:23], v[62:63], 0// 00000000D4BC: D3F30052 02027D16
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[24:25], v[64:65], v[82:85]// 00000000D4C4: D3F3003E 054A8118
	s_waitcnt vmcnt(7) lgkmcnt(6)                              // 00000000D4CC: BF8C0677
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[18:19], v[54:55], v[62:65]// 00000000D4D0: D3F3003E 04FA6D12
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[20:21], v[56:57], v[62:65]// 00000000D4D8: D3F3003E 04FA7114
	s_waitcnt lgkmcnt(5)                                       // 00000000D4E0: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[22:23], v[58:59], 0// 00000000D4E4: D3F30036 02027516
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[24:25], v[60:61], v[54:57]// 00000000D4EC: D3F30036 04DA7918
	v_add_u32_e32 v72, 0x1000, v81                             // 00000000D4F4: 6890A2FF 00001000
	s_mov_b32 s20, s14                                         // 00000000D4FC: BE94000E
	s_mov_b32 s21, s0                                          // 00000000D500: BE950000
	s_waitcnt lgkmcnt(4)                                       // 00000000D504: BF8CC47F
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[18:19], v[46:47], v[54:57]// 00000000D508: D3F3003A 04DA5D12
	s_nop 2                                                    // 00000000D510: BF800002
	buffer_load_dwordx4 v[54:57], v72, s[20:23], 0 offen       // 00000000D514: E05C1000 80053648
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[20:21], v[48:49], v[58:61]// 00000000D51C: D3F3003A 04EA6114
	buffer_load_dwordx4 v[46:49], v72, s[20:23], 0 offen offset:1024// 00000000D524: E05C1400 80052E48
	s_waitcnt lgkmcnt(0)                                       // 00000000D52C: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[80:83], v[22:23], v[50:51], 0// 00000000D530: D3F30050 02026516
	s_barrier                                                  // 00000000D538: BF8A0000
	v_add_u32_e32 v72, v93, v91                                // 00000000D53C: 6890B75D
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[24:25], v[52:53], v[80:83]// 00000000D540: D3F30032 05426918
	s_waitcnt vmcnt(8)                                         // 00000000D548: BF8C0F78
	ds_write_b128 v72, v[30:33]                                // 00000000D54C: D9BE0000 00001E48
	v_add_u32_e32 v30, v72, v92                                // 00000000D554: 683CB948
	s_waitcnt vmcnt(7)                                         // 00000000D558: BF8C0F77
	ds_write_b128 v30, v[26:29] offset:128                     // 00000000D55C: D9BE0080 00001A1E
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[18:19], v[38:39], v[50:53]// 00000000D564: D3F3001A 04CA4D12
	v_fmac_f32_e32 v14, v62, v69                               // 00000000D56C: 761C8B3E
	v_fmac_f32_e32 v15, v63, v69                               // 00000000D570: 761E8B3F
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[20:21], v[40:41], v[26:29]// 00000000D574: D3F3001A 046A5114
	v_fmac_f32_e32 v16, v64, v69                               // 00000000D57C: 76208B40
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[22:23], v[42:43], 0// 00000000D580: D3F3001E 02025516
	v_fmac_f32_e32 v17, v65, v69                               // 00000000D588: 76228B41
	v_fmac_f32_e32 v10, v58, v68                               // 00000000D58C: 7614893A
	v_fmac_f32_e32 v11, v59, v68                               // 00000000D590: 7616893B
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[24:25], v[44:45], v[30:33]// 00000000D594: D3F30016 047A5918
	v_fmac_f32_e32 v12, v60, v68                               // 00000000D59C: 7618893C
	v_fmac_f32_e32 v13, v61, v68                               // 00000000D5A0: 761A893D
	v_fmac_f32_e32 v6, v26, v66                                // 00000000D5A4: 760C851A
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[18:19], v[34:35], v[22:25]// 00000000D5A8: D3F30016 045A4512
	v_fmac_f32_e32 v7, v27, v66                                // 00000000D5B0: 760E851B
	v_fmac_f32_e32 v8, v28, v66                                // 00000000D5B4: 7610851C
	v_fmac_f32_e32 v9, v29, v66                                // 00000000D5B8: 7612851D
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[20:21], v[36:37], v[22:25]// 00000000D5BC: D3F30012 045A4914
	s_nop 6                                                    // 00000000D5C4: BF800006
	v_fmac_f32_e32 v2, v18, v67                                // 00000000D5C8: 76048712
	v_fmac_f32_e32 v3, v19, v67                                // 00000000D5CC: 76068713
	v_fmac_f32_e32 v4, v20, v67                                // 00000000D5D0: 76088714
	v_fmac_f32_e32 v5, v21, v67                                // 00000000D5D4: 760A8715
	s_waitcnt lgkmcnt(0)                                       // 00000000D5D8: BF8CC07F
	s_barrier                                                  // 00000000D5DC: BF8A0000
	ds_read_b128 v[34:37], v70                                 // 00000000D5E0: D9FE0000 22000046
	ds_read_b128 v[18:21], v70 offset:2048                     // 00000000D5E8: D9FE0800 12000046
	s_waitcnt vmcnt(1) lgkmcnt(1)                              // 00000000D5F0: BF8C0171
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[54:55], v[34:35], 0// 00000000D5F4: D3F30026 02024536
	s_waitcnt lgkmcnt(0)                                       // 00000000D5FC: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[32:35], v[54:55], v[18:19], 0// 00000000D600: D3F30020 02022536
	ds_read_b128 v[24:27], v70 offset:4096                     // 00000000D608: D9FE1000 18000046
	ds_read_b128 v[28:31], v70 offset:6144                     // 00000000D610: D9FE1800 1C000046
	s_waitcnt lgkmcnt(1)                                       // 00000000D618: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[54:55], v[24:25], 0// 00000000D61C: D3F3002A 02023136
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[56:57], v[36:37], v[38:41]// 00000000D624: D3F30016 049A4938
	v_mfma_f32_16x16x32_fp8_fp8 v[36:39], v[56:57], v[20:21], v[32:35]// 00000000D62C: D3F30024 04822938
	ds_read_b128 v[18:21], v71                                 // 00000000D634: D9FE0000 12000047
	s_nop 1                                                    // 00000000D63C: BF800001
	ds_read_b128 v[32:35], v71 offset:2048                     // 00000000D640: D9FE0800 20000047
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 00000000D648: BF8C0170
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[46:47], v[18:19], v[22:25]// 00000000D64C: D3F30016 045A252E
	s_mul_i32 s6, s33, s10                                     // 00000000D654: 92060A21
	s_waitcnt lgkmcnt(0)                                       // 00000000D658: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[50:53], v[46:47], v[32:33], v[36:39]// 00000000D65C: D3F30032 0492412E
	v_mul_f32_e32 v61, v79, v77                                // 00000000D664: 0A7A9B4F
	v_mul_f32_e32 v60, v78, v77                                // 00000000D668: 0A789B4E
	v_mul_f32_e32 v59, v76, v77                                // 00000000D66C: 0A769B4C
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[48:49], v[20:21], v[22:25]// 00000000D670: D3F30026 045A2930
	v_mul_f32_e32 v58, v75, v77                                // 00000000D678: 0A749B4B
	s_nop 1                                                    // 00000000D67C: BF800001
	ds_read_b128 v[22:25], v71 offset:4096                     // 00000000D680: D9FE1000 16000047
	ds_read_b128 v[18:21], v71 offset:6144                     // 00000000D688: D9FE1800 12000047
	v_mfma_f32_16x16x32_fp8_fp8 v[32:35], v[48:49], v[34:35], v[50:53]// 00000000D690: D3F30020 04CA4530
	s_nop 0                                                    // 00000000D698: BF800000
	v_fmac_f32_e32 v14, v38, v61                               // 00000000D69C: 761C7B26
	v_fmac_f32_e32 v15, v39, v61                               // 00000000D6A0: 761E7B27
	v_fmac_f32_e32 v16, v40, v61                               // 00000000D6A4: 76207B28
	v_mfma_f32_16x16x32_fp8_fp8 v[36:39], v[56:57], v[26:27], v[42:45]// 00000000D6A8: D3F30024 04AA3538
	v_fmac_f32_e32 v17, v41, v61                               // 00000000D6B0: 76227B29
	s_nop 0                                                    // 00000000D6B4: BF800000
	v_fmac_f32_e32 v10, v32, v60                               // 00000000D6B8: 76147920
	s_waitcnt lgkmcnt(1)                                       // 00000000D6BC: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[36:39], v[46:47], v[22:23], v[36:39]// 00000000D6C0: D3F30024 04922D2E
	v_fmac_f32_e32 v11, v33, v60                               // 00000000D6C8: 76167921
	v_mfma_f32_16x16x32_fp8_fp8 v[24:27], v[48:49], v[24:25], v[36:39]// 00000000D6CC: D3F30018 04923130
	v_fmac_f32_e32 v12, v34, v60                               // 00000000D6D4: 76187922
	v_fmac_f32_e32 v13, v35, v60                               // 00000000D6D8: 761A7923
	v_mfma_f32_16x16x32_fp8_fp8 v[32:35], v[54:55], v[28:29], 0// 00000000D6DC: D3F30020 02023936
	s_nop 3                                                    // 00000000D6E4: BF800003
	v_fmac_f32_e32 v6, v24, v59                                // 00000000D6E8: 760C7718
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[56:57], v[30:31], v[32:35]// 00000000D6EC: D3F3001C 04823D38
	v_fmac_f32_e32 v7, v25, v59                                // 00000000D6F4: 760E7719
	v_fmac_f32_e32 v8, v26, v59                                // 00000000D6F8: 7610771A
	s_waitcnt lgkmcnt(0)                                       // 00000000D6FC: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[46:47], v[18:19], v[28:31]// 00000000D700: D3F30016 0472252E
	v_fmac_f32_e32 v9, v27, v59                                // 00000000D708: 7612771B
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[48:49], v[20:21], v[22:25]// 00000000D70C: D3F30012 045A2930
	s_nop 6                                                    // 00000000D714: BF800006
	v_fmac_f32_e32 v2, v18, v58                                // 00000000D718: 76047512
	v_fmac_f32_e32 v3, v19, v58                                // 00000000D71C: 76067513
	v_fmac_f32_e32 v4, v20, v58                                // 00000000D720: 76087514
	v_fmac_f32_e32 v5, v21, v58                                // 00000000D724: 760A7515
	v_and_b32_e32 v19, 60, v1                                  // 00000000D728: 262602BC
	v_lshrrev_b32_e32 v18, 3, v0                               // 00000000D72C: 20240083
	v_lshlrev_b32_e32 v1, 3, v0                                // 00000000D730: 24020083
	v_and_b32_e32 v1, 56, v1                                   // 00000000D734: 260202B8
	s_waitcnt lgkmcnt(0)                                       // 00000000D738: BF8CC07F
	s_barrier                                                  // 00000000D73C: BF8A0000
	v_lshlrev_b32_e32 v0, 8, v0                                // 00000000D740: 24000088
	v_and_b32_e32 v0, 0xf00, v0                                // 00000000D744: 260000FF 00000F00
	v_lshl_or_b32 v0, v19, 2, v0                               // 00000000D74C: D2000000 04010513
	ds_write_b128 v0, v[14:17]                                 // 00000000D754: D9BE0000 00000E00
	ds_write_b128 v0, v[10:13] offset:4096                     // 00000000D75C: D9BE1000 00000A00
	s_waitcnt lgkmcnt(0)                                       // 00000000D764: BF8CC07F
	s_barrier                                                  // 00000000D768: BF8A0000
	v_lshlrev_b32_e32 v10, 2, v1                               // 00000000D76C: 24140282
	v_lshl_or_b32 v20, v18, 8, v10                             // 00000000D770: D2000014 04291112
	ds_read_b128 v[14:17], v20                                 // 00000000D778: D9FE0000 0E000014
	ds_read_b128 v[10:13], v20 offset:16                       // 00000000D780: D9FE0010 0A000014
	s_add_i32 s6, s6, s9                                       // 00000000D788: 81060906
	v_lshl_or_b32 v1, s2, 6, v1                                // 00000000D78C: D2000001 04050C02
	v_lshl_or_b32 v19, s3, 6, v18                              // 00000000D794: D2000013 04490C03
	v_mul_lo_u32 v21, v19, s10                                 // 00000000D79C: D2850015 00001513
	s_waitcnt lgkmcnt(0)                                       // 00000000D7A4: BF8CC07F
	v_bfe_u32 v28, v12, 16, 1                                  // 00000000D7A8: D1C8001C 0205210C
	v_bfe_u32 v27, v13, 16, 1                                  // 00000000D7B0: D1C8001B 0205210D
	v_bfe_u32 v26, v10, 16, 1                                  // 00000000D7B8: D1C8001A 0205210A
	v_bfe_u32 v25, v11, 16, 1                                  // 00000000D7C0: D1C80019 0205210B
	v_bfe_u32 v24, v16, 16, 1                                  // 00000000D7C8: D1C80018 02052110
	v_bfe_u32 v23, v17, 16, 1                                  // 00000000D7D0: D1C80017 02052111
	v_bfe_u32 v22, v14, 16, 1                                  // 00000000D7D8: D1C80016 0205210E
	v_bfe_u32 v18, v15, 16, 1                                  // 00000000D7E0: D1C80012 0205210F
	s_movk_i32 s12, 0x7fff                                     // 00000000D7E8: B00C7FFF
	v_add3_u32 v18, v15, v18, s12                              // 00000000D7EC: D1FF0012 0032250F
	v_add3_u32 v22, v14, v22, s12                              // 00000000D7F4: D1FF0016 00322D0E
	v_add3_u32 v23, v17, v23, s12                              // 00000000D7FC: D1FF0017 00322F11
	v_add3_u32 v24, v16, v24, s12                              // 00000000D804: D1FF0018 00323110
	v_add3_u32 v25, v11, v25, s12                              // 00000000D80C: D1FF0019 0032330B
	v_add3_u32 v26, v10, v26, s12                              // 00000000D814: D1FF001A 0032350A
	v_add3_u32 v27, v13, v27, s12                              // 00000000D81C: D1FF001B 0032370D
	v_add3_u32 v28, v12, v28, s12                              // 00000000D824: D1FF001C 0032390C
	v_lshrrev_b32_e32 v29, 16, v28                             // 00000000D82C: 203A3890
	v_lshrrev_b32_e32 v28, 16, v27                             // 00000000D830: 20383690
	v_lshrrev_b32_e32 v27, 16, v26                             // 00000000D834: 20363490
	v_lshrrev_b32_e32 v26, 16, v25                             // 00000000D838: 20343290
	v_lshrrev_b32_e32 v25, 16, v24                             // 00000000D83C: 20323090
	v_lshrrev_b32_e32 v24, 16, v23                             // 00000000D840: 20302E90
	v_lshrrev_b32_e32 v23, 16, v22                             // 00000000D844: 202E2C90
	v_lshrrev_b32_e32 v22, 16, v18                             // 00000000D848: 202C2490
	v_mov_b32_e32 v18, 0x7fc0                                  // 00000000D84C: 7E2402FF 00007FC0
	v_cmp_o_f32_e32 vcc, v12, v12                              // 00000000D854: 7C8E190C
	s_nop 1                                                    // 00000000D858: BF800001
	v_cndmask_b32_e32 v12, v18, v29, vcc                       // 00000000D85C: 00183B12
	v_cmp_o_f32_e32 vcc, v13, v13                              // 00000000D860: 7C8E1B0D
	s_nop 1                                                    // 00000000D864: BF800001
	v_cndmask_b32_e32 v13, v18, v28, vcc                       // 00000000D868: 001A3912
	s_mov_b32 s11, 0x5040100                                   // 00000000D86C: BE8B00FF 05040100
	v_perm_b32 v13, v13, v12, s11                              // 00000000D874: D1ED000D 002E190D
	v_cmp_o_f32_e32 vcc, v10, v10                              // 00000000D87C: 7C8E150A
	s_nop 1                                                    // 00000000D880: BF800001
	v_cndmask_b32_e32 v10, v18, v27, vcc                       // 00000000D884: 00143712
	v_cmp_o_f32_e32 vcc, v11, v11                              // 00000000D888: 7C8E170B
	s_nop 1                                                    // 00000000D88C: BF800001
	v_cndmask_b32_e32 v11, v18, v26, vcc                       // 00000000D890: 00163512
	v_perm_b32 v12, v11, v10, s11                              // 00000000D894: D1ED000C 002E150B
	v_cmp_o_f32_e32 vcc, v16, v16                              // 00000000D89C: 7C8E2110
	s_nop 1                                                    // 00000000D8A0: BF800001
	v_cndmask_b32_e32 v10, v18, v25, vcc                       // 00000000D8A4: 00143312
	v_cmp_o_f32_e32 vcc, v17, v17                              // 00000000D8A8: 7C8E2311
	s_nop 1                                                    // 00000000D8AC: BF800001
	v_cndmask_b32_e32 v11, v18, v24, vcc                       // 00000000D8B0: 00163112
	v_perm_b32 v11, v11, v10, s11                              // 00000000D8B4: D1ED000B 002E150B
	v_cmp_o_f32_e32 vcc, v14, v14                              // 00000000D8BC: 7C8E1D0E
	s_nop 1                                                    // 00000000D8C0: BF800001
	v_cndmask_b32_e32 v10, v18, v23, vcc                       // 00000000D8C4: 00142F12
	v_cmp_o_f32_e32 vcc, v15, v15                              // 00000000D8C8: 7C8E1F0F
	s_nop 1                                                    // 00000000D8CC: BF800001
	v_cndmask_b32_e32 v14, v18, v22, vcc                       // 00000000D8D0: 001C2D12
	v_perm_b32 v10, v14, v10, s11                              // 00000000D8D4: D1ED000A 002E150E
	v_cmp_gt_i32_e64 s[0:1], s9, v1                            // 00000000D8DC: D0C40000 00020209
	v_cmp_gt_i32_e32 vcc, s8, v19                              // 00000000D8E4: 7D882608
	s_lshl_b32 s6, s6, 1                                       // 00000000D8E8: 8E068106
	s_and_b32 s5, s5, 0xffff                                   // 00000000D8EC: 8605FF05 0000FFFF
	s_mov_b32 s7, 0x20000                                      // 00000000D8F4: BE8700FF 00020000
	v_add_lshl_u32 v14, v21, v1, 1                             // 00000000D8FC: D1FE000E 02060315
	v_bfrev_b32_e32 v15, 1                                     // 00000000D904: 7E1E5881
	s_and_b64 s[2:3], vcc, s[0:1]                              // 00000000D908: 8682006A
	v_cndmask_b32_e64 v1, v15, 0, s[2:3]                       // 00000000D90C: D1000001 0009010F
	v_add_u32_e32 v1, v1, v14                                  // 00000000D914: 68021D01
	buffer_store_dwordx4 v[10:13], v1, s[4:7], 0 offen         // 00000000D918: E07C1000 80010A01
	s_waitcnt lgkmcnt(0)                                       // 00000000D920: BF8CC07F
	s_barrier                                                  // 00000000D924: BF8A0000
	ds_write_b128 v0, v[6:9]                                   // 00000000D928: D9BE0000 00000600
	ds_write_b128 v0, v[2:5] offset:4096                       // 00000000D930: D9BE1000 00000200
	s_waitcnt lgkmcnt(0)                                       // 00000000D938: BF8CC07F
	s_barrier                                                  // 00000000D93C: BF8A0000
	ds_read_b128 v[0:3], v20 offset:16                         // 00000000D940: D9FE0010 00000014
	ds_read_b128 v[4:7], v20                                   // 00000000D948: D9FE0000 04000014
	v_or_b32_e32 v8, 32, v19                                   // 00000000D950: 281026A0
	s_waitcnt lgkmcnt(1)                                       // 00000000D954: BF8CC17F
	v_bfe_u32 v19, v2, 16, 1                                   // 00000000D958: D1C80013 02052102
	v_bfe_u32 v17, v3, 16, 1                                   // 00000000D960: D1C80011 02052103
	v_bfe_u32 v16, v0, 16, 1                                   // 00000000D968: D1C80010 02052100
	v_bfe_u32 v13, v1, 16, 1                                   // 00000000D970: D1C8000D 02052101
	s_waitcnt lgkmcnt(0)                                       // 00000000D978: BF8CC07F
	v_bfe_u32 v12, v6, 16, 1                                   // 00000000D97C: D1C8000C 02052106
	v_bfe_u32 v11, v7, 16, 1                                   // 00000000D984: D1C8000B 02052107
	v_bfe_u32 v10, v4, 16, 1                                   // 00000000D98C: D1C8000A 02052104
	v_bfe_u32 v9, v5, 16, 1                                    // 00000000D994: D1C80009 02052105
	v_add3_u32 v9, v5, v9, s12                                 // 00000000D99C: D1FF0009 00321305
	v_add3_u32 v10, v4, v10, s12                               // 00000000D9A4: D1FF000A 00321504
	v_add3_u32 v11, v7, v11, s12                               // 00000000D9AC: D1FF000B 00321707
	v_add3_u32 v12, v6, v12, s12                               // 00000000D9B4: D1FF000C 00321906
	v_add3_u32 v13, v1, v13, s12                               // 00000000D9BC: D1FF000D 00321B01
	v_add3_u32 v16, v0, v16, s12                               // 00000000D9C4: D1FF0010 00322100
	v_add3_u32 v17, v3, v17, s12                               // 00000000D9CC: D1FF0011 00322303
	v_add3_u32 v19, v2, v19, s12                               // 00000000D9D4: D1FF0013 00322702
	v_cmp_o_f32_e32 vcc, v2, v2                                // 00000000D9DC: 7C8E0502
	s_nop 1                                                    // 00000000D9E0: BF800001
	v_cndmask_b32_sdwa v2, v18, v19, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000D9E4: 000426F9 05060612
	v_cmp_o_f32_e32 vcc, v3, v3                                // 00000000D9EC: 7C8E0703
	s_nop 1                                                    // 00000000D9F0: BF800001
	v_cndmask_b32_sdwa v3, v18, v17, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000D9F4: 000622F9 05060612
	v_perm_b32 v3, v3, v2, s11                                 // 00000000D9FC: D1ED0003 002E0503
	v_cmp_o_f32_e32 vcc, v0, v0                                // 00000000DA04: 7C8E0100
	s_nop 1                                                    // 00000000DA08: BF800001
	v_cndmask_b32_sdwa v0, v18, v16, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000DA0C: 000020F9 05060612
	v_cmp_o_f32_e32 vcc, v1, v1                                // 00000000DA14: 7C8E0301
	s_nop 1                                                    // 00000000DA18: BF800001
	v_cndmask_b32_sdwa v1, v18, v13, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000DA1C: 00021AF9 05060612
	v_perm_b32 v2, v1, v0, s11                                 // 00000000DA24: D1ED0002 002E0101
	v_cmp_o_f32_e32 vcc, v6, v6                                // 00000000DA2C: 7C8E0D06
	s_nop 1                                                    // 00000000DA30: BF800001
	v_cndmask_b32_sdwa v0, v18, v12, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000DA34: 000018F9 05060612
	v_cmp_o_f32_e32 vcc, v7, v7                                // 00000000DA3C: 7C8E0F07
	s_nop 1                                                    // 00000000DA40: BF800001
	v_cndmask_b32_sdwa v1, v18, v11, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000DA44: 000216F9 05060612
	v_perm_b32 v1, v1, v0, s11                                 // 00000000DA4C: D1ED0001 002E0101
	v_cmp_o_f32_e32 vcc, v4, v4                                // 00000000DA54: 7C8E0904
	s_nop 1                                                    // 00000000DA58: BF800001
	v_cndmask_b32_sdwa v0, v18, v10, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000DA5C: 000014F9 05060612
	v_cmp_o_f32_e32 vcc, v5, v5                                // 00000000DA64: 7C8E0B05
	s_nop 1                                                    // 00000000DA68: BF800001
	v_cndmask_b32_sdwa v4, v18, v9, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000DA6C: 000812F9 05060612
	v_perm_b32 v0, v4, v0, s11                                 // 00000000DA74: D1ED0000 002E0104
	v_cmp_gt_i32_e32 vcc, s8, v8                               // 00000000DA7C: 7D881008
	s_lshl_b32 s2, s10, 6                                      // 00000000DA80: 8E02860A
	s_and_b64 s[0:1], s[0:1], vcc                              // 00000000DA84: 86806A00
	v_cndmask_b32_e64 v4, v15, 0, s[0:1]                       // 00000000DA88: D1000004 0001010F
	v_add3_u32 v4, v14, s2, v4                                 // 00000000DA90: D1FF0004 0410050E
	buffer_store_dwordx4 v[0:3], v4, s[4:7], 0 offen           // 00000000DA98: E07C1000 80010004
	s_endpgm                                                   // 00000000DAA0: BF810000
		...
