library(readxl)
data <- read_excel("Part.xlsx")
data$denominatore<-(1/data$B365CH+1/data$B365CD+1/data$B365CA)
data$percentualeH<-(1/data$B365CH)/data$denominatore
data$percentualeD<-(1/data$B365CD)/data$denominatore
data$percentualeA<-(1/data$B365CA)/data$denominatore
data$differenzaquota1<-abs(data$B365CH-data$B365CA)
data$differenzapercentuale1<-abs(data$percentualeH-data$percentualeA)
data$differenzaquota2<-abs(data$B365CH-data$B365CD)
data$differenzapercentuale2<-abs(data$percentualeD-data$percentualeH)
data$differenzaquota3<-abs(data$B365CA-data$B365CD)
data$differenzapercentuale3<-abs(data$percentualeD-data$percentualeA)
data$FTR<-ifelse(data$FTR=="D","X","12")
data$FTR<-as.factor(data$FTR)
data$HomeTeam2<-as.factor(data$HomeTeam2)
data$AwayTeam2<-as.factor(data$AwayTeam2)
names(data)
prova<-data[,c(107,108,8, 65, 66, 67,89,90)]#,109:118 
#for (i in 7:12){
  #prova[,i]<-as.factor(as.data.frame(prova[,i]))
#}
names(prova)[7]<-"B365Cmag2.5"
names(prova)[8]<-"B365Cmin2.5"
train.index <- sample(c(1:dim(prova)[1]), dim(prova)[1]*0.7) 
train.df <- prova[train.index, ]
test.df <- prova[-train.index, ]
table(train.df$FTR)/nrow(train.df)
table(test.df$FTR)/nrow(test.df)
trainaiv<-train.df
testnaiv<-test.df

# trainaiv$Punti=ifelse(trainaiv$Punti=="1","X1",ifelse(trainaiv$Punti=="0","X","X2"))
# trainaiv$Punti<- as.factor(trainaiv$Punti)
# 
# testnaiv$Punti=ifelse(testnaiv$Punti=="1","X1",ifelse(testnaiv$Punti=="0","X","X2"))
# testnaiv$Punti<- as.factor(testnaiv$Punti)

#set.seed(7)
library(caret)
# redo with subset of numeric vars
numeric <- sapply(trainaiv, function(x) is.numeric(x))
numeric <-trainaiv[, numeric]

#set.seed(7)
# library(corrgram)
# corrgram(numeric, order=TRUE,
#          upper.panel=panel.cor, main="vote")
correlatedPredictors = findCorrelation(cor(numeric), cutoff = 0.90, names = TRUE)
correlatedPredictors

#library(PerformanceAnalytics)
#chart.Correlation(numeric , histogram=TRUE, pch=22)
trainaiv<-trainaiv[ , !(names(trainaiv) %in% correlatedPredictors)]
testnaiv<-testnaiv[ , !(names(testnaiv) %in% correlatedPredictors)]
#set.seed(7)
names(trainaiv)
#trainaiv <- trainaiv[,-c(5)]
#testnaiv<-testnaiv[,-c(5)]

nzv <- nearZeroVar(trainaiv, saveMetrics = TRUE) #--> aia, home tactic level e away tactic level sono afflitte da nzv...
nominzv<-rownames(nzv[which(nzv$nzv==T),])

names(trainaiv)
trainaiv<-trainaiv[ , !(names(trainaiv) %in% nominzv)]
testnaiv<-testnaiv[ , !(names(testnaiv) %in% nominzv)]

library(klaR)

#set.seed(7)

naive_all4 <- NaiveBayes(FTR ~ ., data = trainaiv, usekernel = FALSE)
naive_all4$apriori #la proporzione del dataset di train
#plot(naive_all4)
pred_test <- predict(naive_all4, testnaiv, type="class")
pred_test2 <- predict(naive_all4, trainaiv, type="class")

library(caret)
confusionMatrix(pred_test$class, testnaiv$FTR, positive="X") #Accuracy test 0.7735
confusionMatrix(pred_test2$class, trainaiv$FTR, positive="X")


# Grafici -----------------------------------------------------------------


summary(data$differenzapercentuale3[which(data$FTR=='H')])
table(data$FTR[which(data$differenzapercentuale3<=0.05)])

tab1<-table(data$HTR,data$FTR)
tab1
prop.table(tab1, margin = 1)

require(gridExtra)
library(ggplot2)
plot1<-ggplot(data, aes(x=data$FTR,y=data$B365CH)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "B365H")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot2<-ggplot(data, aes(x=data$FTR,y=data$B365CD)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "B365D")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot3<-ggplot(data, aes(x=data$FTR,y=data$B365CA)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "B365A")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

grid.arrange(plot1, plot2, plot3, ncol=3)

#--------------------------------------#

require(gridExtra)
library(ggplot2)
plot4<-ggplot(data, aes(x=data$FTR,y=data$percentualeH)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "Probabilità vittoria casa (B365)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot5<-ggplot(data, aes(x=data$FTR,y=data$percentualeD)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "Probabilità pareggio (B365)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot6<-ggplot(data, aes(x=data$FTR,y=data$percentualeA)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "Probabilità vittoria trasferta (B365)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

grid.arrange(plot4, plot5, plot6, ncol=3)

#----------------------------#

require(gridExtra)
library(ggplot2)
plot7<-ggplot(data, aes(x=data$FTR,y=data$differenzaquota1)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "abs(QuotaA-QuotaH)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot8<-ggplot(data, aes(x=data$FTR,y=data$differenzapercentuale1)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "abs(vittoriaA%-VittoriaH%)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot9<-ggplot(data, aes(x=data$FTR,y=data$differenzaquota2)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "abs(QuotaD-QuotaH)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot10<-ggplot(data, aes(x=data$FTR,y=data$differenzapercentuale2)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "abs(vittoriaD%-VittoriaH%)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot11<-ggplot(data, aes(x=data$FTR,y=data$differenzaquota3)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "abs(QuotaA-QuotaD)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)

plot12<-ggplot(data, aes(x=data$FTR,y=data$differenzapercentuale3)) + 
  geom_violin(trim=FALSE, fill="gray")+
  labs(title="",x="FTR", y = "abs(vittoriaA%-VittoriaD%)")+
  geom_boxplot(width=0.1)+
  theme_classic()+
  stat_summary(fun.y=mean, geom="point", shape=20, size=3.5, color="red", fill="red")+
  stat_summary(fun.y=mean, geom="label", aes(label = round(..y.., 2)), hjust = -0.2)
grid.arrange(plot7,plot8,plot9,plot10,plot11, plot12, nrow=3,ncol=2)

distrib<-data$B365CD[which(data$FTR=='H')]
distrib<-distrib[!is.na(distrib)]

hist(distrib)
m1<-mean(distrib)
median(distrib)
sqrt(var(distrib))


